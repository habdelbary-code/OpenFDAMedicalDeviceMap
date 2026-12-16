"""API tests against a temporary database holding the SYNTHETIC dataset (tests/synthetic.py)."""

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient

from device_map import api, queries
from tests.synthetic import load_synthetic


@pytest.fixture
def client(engine, tmp_path):
    load_synthetic(engine, tmp_path)
    with TestClient(api.create_app(engine), raise_server_exceptions=False) as test_client:
        yield test_client


def test_list_product_codes(client):
    response = client.get("/api/product-codes")
    assert response.status_code == 200
    body = response.json()
    assert body["data_as_of"] == "2000-01-01"
    assert [c["code"] for c in body["product_codes"]] == ["AAA", "BBB", "CCC"]
    aaa = body["product_codes"][0]
    assert aaa == {
        "code": "AAA",
        "name": "Synthetic A",
        "family": "Family A",
        "role": "original",
        "total": 5,
        "single_use": 2,
        "not_labelled": 2,
        "not_stated": 1,
        "kits": 1,
        "companies": 3,
        "companies_not_labelled": 1,
        "single_use_share": 0.5,
    }


def test_code_with_zero_devices_has_null_share(client):
    ccc = client.get("/api/product-codes/CCC").json()["summary"]
    assert ccc["total"] == 0
    assert ccc["single_use_share"] is None


def test_one_product_code_with_family(client):
    response = client.get("/api/product-codes/AAA")
    assert response.status_code == 200
    body = response.json()
    assert body["summary"]["code"] == "AAA"
    assert body["family_codes"] == ["BBB"]
    assert client.get("/api/product-codes/CCC").json()["family_codes"] == []


def test_examples_are_not_labelled_single_use(client):
    response = client.get("/api/product-codes/AAA/examples")
    assert response.status_code == 200
    body = response.json()
    assert body["label"] == "Not labelled single-use"
    assert body["total_groups"] == 2
    assert [i["brand_name"] for i in body["items"]] == ["B2", "B3"]
    first = body["items"][0]
    assert first["example_di"] == "0000000000003"
    assert first["accessgudid_url"] == "https://accessgudid.nlm.nih.gov/devices/0000000000003"


def test_examples_limit(client):
    body = client.get("/api/product-codes/AAA/examples?limit=1").json()
    assert len(body["items"]) == 1
    assert body["total_groups"] == 2


@pytest.mark.parametrize("limit", [0, 101, -1, "x"])
def test_examples_limit_out_of_bounds(client, limit):
    assert client.get(f"/api/product-codes/AAA/examples?limit={limit}").status_code == 422


@pytest.mark.parametrize("limit", [1, 100])
def test_examples_limit_bounds_accepted(client, limit):
    assert client.get(f"/api/product-codes/AAA/examples?limit={limit}").status_code == 200


@pytest.mark.parametrize("code", ["aaa", "AAAA", "A1A", "A%20A"])
def test_malformed_code_is_422(client, code):
    assert client.get(f"/api/product-codes/{code}").status_code == 422
    assert client.get(f"/api/product-codes/{code}/examples").status_code == 422


def test_unknown_code_is_404_with_message(client):
    for path in ("/api/product-codes/ZZZ", "/api/product-codes/ZZZ/examples"):
        response = client.get(path)
        assert response.status_code == 404
        assert response.json() == {"detail": "Product code ZZZ is not in the study."}
        assert "Cache-Control" not in response.headers


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_returns_503_when_database_is_unreachable(client):
    # Port 1 on this machine refuses connections; no request leaves the computer.
    client.app.state.engine = sa.create_engine(
        "postgresql+psycopg://nobody@127.0.0.1:1/none", connect_args={"connect_timeout": 2}
    )
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json() == {"status": "unavailable"}


def test_security_headers_and_cache_on_api(client):
    response = client.get("/api/product-codes")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert response.headers["Strict-Transport-Security"] == "max-age=31536000"
    assert response.headers["Cross-Origin-Opener-Policy"] == "same-origin"
    assert "camera=()" in response.headers["Permissions-Policy"]
    assert response.headers["Content-Security-Policy"] == api.CSP
    assert response.headers["Cache-Control"] == "public, max-age=3600"


def test_no_cache_header_outside_api(client):
    assert "Cache-Control" not in client.get("/health").headers


def test_static_page_served_with_csp(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Single-Use Device Map" in response.text
    assert response.headers["Content-Security-Policy"] == api.CSP


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json"])
def test_docs_have_no_csp_but_keep_other_headers(client, path):
    response = client.get(path)
    assert response.status_code == 200
    assert "Content-Security-Policy" not in response.headers
    for name, value in api.SECURITY_HEADERS.items():
        assert response.headers[name] == value


@pytest.mark.parametrize("path", ["/", "/styles.css", "/api/product-codes/ZZZ", "/missing"])
def test_security_headers_on_pages_files_and_errors(client, path):
    response = client.get(path)
    for name, value in api.SECURITY_HEADERS.items():
        assert response.headers[name] == value


def test_gzip_for_large_responses(client):
    response = client.get("/openapi.json", headers={"Accept-Encoding": "gzip"})
    assert response.headers.get("Content-Encoding") == "gzip"


def test_database_error_reveals_nothing(client, monkeypatch, caplog):
    def broken(conn):
        raise sa.exc.OperationalError("SELECT secret_column FROM device", {}, Exception("boom"))

    monkeypatch.setattr(queries, "summary", broken)
    response = client.get("/api/product-codes")
    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error."}
    assert "secret_column" not in response.text
    assert "boom" not in response.text
    assert "Cache-Control" not in response.headers
    assert "secret_column" in caplog.text  # logged on the server instead


def test_no_write_routes(client):
    for method in ("post", "put", "patch", "delete"):
        assert getattr(client, method)("/api/product-codes").status_code == 405


# --- Companies and records (SYNTHETIC data) ------------------------------------------


def dis(response) -> list[str]:
    return [item["di"][-1] for item in response.json()["items"]]


def test_companies_count_records_on_the_market(client):
    body = client.get("/api/product-codes/AAA/companies").json()
    assert body["total_companies"] == 3
    fields = ("company_name", "records", "single_use", "not_labelled", "not_stated")
    assert [tuple(item[f] for f in fields) for item in body["items"]] == [
        ("SYNTH X", 2, 2, 0, 0),
        ("SYNTH Y", 2, 0, 2, 0),
        ("SYNTH Z", 1, 0, 0, 1),
    ]


def test_companies_limit_and_empty_code(client):
    body = client.get("/api/product-codes/AAA/companies?limit=1").json()
    assert len(body["items"]) == 1
    assert body["total_companies"] == 3
    empty = client.get("/api/product-codes/CCC/companies").json()
    assert empty["items"] == [] and empty["total_companies"] == 0
    assert client.get("/api/product-codes/ZZZ/companies").status_code == 404
    assert client.get("/api/product-codes/AAA/companies?limit=101").status_code == 422


def test_records_default_excludes_discontinued(client):
    response = client.get("/api/product-codes/AAA/records")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 5
    assert dis(response) == ["1", "2", "3", "6", "4"]  # by brand, then identifier
    first = body["items"][0]
    assert first["di"] == "0000000000001"
    assert first["accessgudid_url"] == "https://accessgudid.nlm.nih.gov/devices/0000000000001"
    assert first["publish_date"] == "2020-01-01"


def test_records_not_stated_stays_null(client):
    response = client.get("/api/product-codes/AAA/records?label=not_stated")
    assert dis(response) == ["4"]
    assert response.json()["items"][0]["is_single_use"] is None


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("label=single_use", ["1", "2"]),
        ("label=not_labelled", ["3", "6"]),
        ("kit=true", ["6"]),
        ("kit=false", ["1", "2", "3", "4"]),
        ("company=SYNTH%20Y", ["3", "6"]),
        ("company=synth%20y", []),  # exact match only
        ("q=synth%20z", ["4"]),  # case does not matter
        ("q=b1", ["1", "2"]),
        ("q=0000000000006", ["6"]),
        ("q=%25", []),  # a literal %, not a wildcard
        ("q=_", []),
        ("q=%27%20OR%201%3D1%20--", []),  # bound, so not SQL
        ("q=%20%20", ["1", "2", "3", "6", "4"]),  # blank search is no search
        ("published_from=2020-01-01&published_to=2020-01-01", ["1", "2", "3", "6", "4"]),
        ("published_from=2020-01-02", []),
        ("published_to=2019-12-31", []),
        ("label=not_labelled&kit=true", ["6"]),
    ],
)
def test_records_filters(client, query, expected):
    response = client.get(f"/api/product-codes/AAA/records?{query}")
    assert response.status_code == 200
    assert dis(response) == expected
    assert response.json()["total"] == len(expected)


def test_records_sort_and_pages(client):
    descending = client.get("/api/product-codes/AAA/records?sort=brand&order=desc")
    assert dis(descending) == ["4", "6", "3", "1", "2"]
    by_company = client.get("/api/product-codes/AAA/records?sort=company")
    assert dis(by_company) == ["1", "2", "3", "6", "4"]
    page = client.get("/api/product-codes/AAA/records?per_page=2&page=2").json()
    assert [i["di"][-1] for i in page["items"]] == ["3", "6"]
    assert (page["total"], page["page"], page["per_page"]) == (5, 2, 2)
    beyond = client.get("/api/product-codes/AAA/records?page=10").json()
    assert beyond["items"] == [] and beyond["total"] == 5


def test_records_shared_device_appears_under_each_code(client):
    assert dis(client.get("/api/product-codes/BBB/records")) == ["6", "7"]
    assert client.get("/api/product-codes/CCC/records").json()["total"] == 0


@pytest.mark.parametrize(
    "query",
    [
        "sort=di",
        "sort=brand_name;DROP",
        "order=up",
        "label=false",
        "kit=maybe",
        "per_page=101",
        "page=0",
        "published_from=yesterday",
        "q=" + "x" * 101,
    ],
)
def test_records_reject_bad_parameters(client, query):
    assert client.get(f"/api/product-codes/AAA/records?{query}").status_code == 422


def test_records_unknown_code(client):
    assert client.get("/api/product-codes/ZZZ/records").status_code == 404
    assert client.get("/api/product-codes/aaa/records").status_code == 422
