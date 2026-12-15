"""Offline tests for the openFDA client. HTTP is mocked with `responses`.

Response bodies are minimal: meta and results trimmed to what the client reads.
"""

import base64

import pytest
import responses
from responses import matchers

from device_map import openfda

FAKE_KEY = "test-key-not-real"
SEARCH = openfda.code_search("FYA")
PAGE_TWO = openfda.BASE + "?search=x&limit=1000&skip=0&search_after=0%3Dabc"
NOT_FOUND = {"error": {"code": "NOT_FOUND", "message": "No matches found!"}}


def fast(key=None):
    return openfda.session(key, backoff=0)


def body(ids, total=2):
    return {
        "meta": {"last_updated": "2026-12-01", "results": {"total": total}},
        "results": [{"public_device_record_key": i} for i in ids],
    }


def first_page_matcher():
    return [matchers.query_param_matcher({"search": SEARCH, "limit": "1000"})]


@responses.activate
def test_two_linked_pages():
    responses.get(
        openfda.BASE,
        json=body(["a"]),
        headers={"Link": f'<{PAGE_TWO}>; rel="next"'},
        match=first_page_matcher(),
    )
    responses.get(PAGE_TWO, json=body(["b"]))
    got = list(openfda.pages(fast(), SEARCH, pause=0))
    assert [p.data["results"][0]["public_device_record_key"] for p in got] == ["a", "b"]
    assert got[0].raw.startswith(b"{")
    # The next link is followed exactly as the API gave it.
    assert responses.calls[1].request.url == PAGE_TWO


@responses.activate
def test_no_results_yields_nothing():
    responses.get(openfda.BASE, status=404, json=NOT_FOUND)
    assert list(openfda.pages(fast(), SEARCH, pause=0)) == []


@responses.activate
def test_404_without_not_found_body_is_an_error():
    responses.get(openfda.BASE, status=404, body="gateway page")
    with pytest.raises(openfda.OpenFDAError, match="HTTP 404"):
        list(openfda.pages(fast(), SEARCH, pause=0))


@responses.activate
def test_404_on_page_two_is_an_error():
    responses.get(
        openfda.BASE,
        json=body(["a"]),
        headers={"Link": f'<{PAGE_TWO}>; rel="next"'},
        match=first_page_matcher(),
    )
    responses.get(PAGE_TWO, status=404, json=NOT_FOUND)
    with pytest.raises(openfda.OpenFDAError, match="HTTP 404"):
        list(openfda.pages(fast(), SEARCH, pause=0))


@responses.activate
def test_retry_after_429_then_success():
    responses.get(openfda.BASE, status=429, json={"error": {"code": "OVER_RATE_LIMIT"}})
    responses.get(openfda.BASE, json=body(["a"], total=1))
    got = list(openfda.pages(fast(), SEARCH, pause=0))
    assert len(got) == 1
    assert len(responses.calls) == 2


@responses.activate
def test_permanent_500_raises_after_retries():
    responses.get(openfda.BASE, status=500, json={"error": {"code": "SERVER_ERROR"}})
    with pytest.raises(openfda.OpenFDAError, match="HTTP 500"):
        list(openfda.pages(openfda.session(None, retries=2, backoff=0), SEARCH, pause=0))
    assert len(responses.calls) == 3  # first try plus two retries


@responses.activate
def test_next_link_to_another_host_is_refused():
    responses.get(
        openfda.BASE,
        json=body(["a"]),
        headers={"Link": '<https://evil.example/udi.json?search_after=1>; rel="next"'},
    )
    with pytest.raises(openfda.OpenFDAError, match="outside https://api.fda.gov"):
        list(openfda.pages(fast(), SEARCH, pause=0))
    assert len(responses.calls) == 1


def test_plain_http_is_refused():
    with pytest.raises(openfda.OpenFDAError):
        openfda.check_url("http://api.fda.gov/device/udi.json")


@responses.activate
def test_key_sent_once_in_header_never_in_url_or_error():
    responses.get(openfda.BASE, status=500, json={"error": {"code": "SERVER_ERROR"}})
    with pytest.raises(openfda.OpenFDAError) as excinfo:
        list(openfda.pages(openfda.session(FAKE_KEY, retries=0), SEARCH, pause=0))
    request = responses.calls[0].request
    expected = "Basic " + base64.b64encode(f"{FAKE_KEY}:".encode()).decode()
    assert request.headers["Authorization"] == expected
    assert FAKE_KEY not in request.url
    assert "api_key" not in request.url
    assert FAKE_KEY not in str(excinfo.value)
    assert "api.fda.gov" not in str(excinfo.value)


@responses.activate
def test_network_error_message_has_no_url():
    import requests

    responses.get(openfda.BASE, body=requests.ConnectionError(f"{openfda.BASE}?x={FAKE_KEY}"))
    with pytest.raises(openfda.OpenFDAError) as excinfo:
        list(openfda.pages(fast(FAKE_KEY), SEARCH, pause=0))
    assert str(excinfo.value) == "Network error: ConnectionError"


@responses.activate
def test_count_returns_results_or_empty():
    # Count terms for is_single_use are numbers (docs/api-contract.md, question c).
    responses.get(
        openfda.BASE,
        json={"meta": {}, "results": [{"term": 1, "count": 3}, {"term": 0, "count": 2}]},
        match=[matchers.query_param_matcher({"search": SEARCH, "count": "is_single_use"})],
    )
    assert openfda.count(fast(), SEARCH, "is_single_use") == [
        {"term": 1, "count": 3},
        {"term": 0, "count": 2},
    ]
    responses.get(openfda.BASE, status=404, json=NOT_FOUND)
    assert openfda.count(fast(), openfda.code_search("ZZZ"), "is_single_use") == []
