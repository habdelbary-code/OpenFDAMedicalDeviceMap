"""Offline tests for the fetch command. HTTP is mocked; files go to pytest's tmp_path.

Records are synthetic and reduced to the fields fetch reads (identifiers and
public_device_record_key). Real records are in tests/fixtures/udi_sample.json.
"""

import json

import pytest
import responses
from responses import matchers

from device_map import fetch, openfda

RELEASE = "2026-12-01"
PAGE_TWO = openfda.BASE + "?search=x&limit=1000&skip=0&search_after=0%3Dabc"


def record(n):
    return {
        "public_device_record_key": f"key-{n}",
        "identifiers": [
            {"id": f"0000{n}", "type": "Primary"},
            {"id": f"1000{n}", "type": "Package"},
        ],
    }


def page(records, total, release=RELEASE):
    return {"meta": {"last_updated": release, "results": {"total": total}}, "results": records}


def mock_release(release=RELEASE):
    responses.get(
        openfda.BASE,
        json=page([], 999, release),
        match=[matchers.query_param_matcher({"limit": "1"})],
    )


def mock_pages(first, second=None):
    first_match = [
        matchers.query_param_matcher({"search": openfda.code_search("FYA"), "limit": "1000"})
    ]
    if second is None:
        responses.get(openfda.BASE, json=first, match=first_match)
        return
    responses.get(
        openfda.BASE, json=first, headers={"Link": f'<{PAGE_TWO}>; rel="next"'}, match=first_match
    )
    responses.get(PAGE_TWO, json=second)


def run(tmp_path, force=False):
    return fetch.run(["FYA"], tmp_path, force=force, s=openfda.session(None, backoff=0), pause=0)


@responses.activate
def test_complete_download_writes_pages_then_manifest(tmp_path):
    mock_release()
    mock_pages(page([record(1), record(2)], 3), page([record(3)], 3))
    assert run(tmp_path) == {"FYA": "fetched"}

    folder = tmp_path / RELEASE / "FYA"
    assert sorted(p.name for p in folder.iterdir()) == [
        "manifest.json",
        "page-0001.json",
        "page-0002.json",
    ]
    manifest = json.loads((folder / "manifest.json").read_text())
    assert manifest["code"] == "FYA"
    assert manifest["last_updated"] == RELEASE
    assert manifest["total"] == 3
    assert manifest["pages"] == 2
    assert "fetched_at" in manifest
    # Pages are saved exactly as received.
    assert json.loads((folder / "page-0002.json").read_text())["results"] == [record(3)]
    assert not list(tmp_path.glob(f"{RELEASE}/.FYA.partial-*"))


@responses.activate
def test_missing_records_fail_and_mark_nothing_complete(tmp_path):
    mock_release()
    mock_pages(page([record(1), record(2)], 3))
    with pytest.raises(fetch.FetchError, match="meta.results.total is 3; records received 2"):
        run(tmp_path)
    assert not (tmp_path / RELEASE / "FYA").exists()


@responses.activate
def test_duplicate_primary_identifier_fails(tmp_path):
    duplicate = record(2) | {"identifiers": record(1)["identifiers"]}
    mock_release()
    mock_pages(page([record(1), duplicate], 2))
    with pytest.raises(fetch.FetchError, match="distinct primary identifiers 1"):
        run(tmp_path)


@responses.activate
def test_finished_code_is_skipped_without_download(tmp_path):
    mock_release()
    mock_pages(page([record(1)], 1))
    run(tmp_path)
    calls_after_first_run = len(responses.calls)

    assert run(tmp_path) == {"FYA": "skipped"}
    # Only the one release check; no page was requested again.
    assert len(responses.calls) == calls_after_first_run + 1
    assert responses.calls[-1].request.params == {"limit": "1"}


@responses.activate
def test_changed_last_updated_stops_the_run(tmp_path):
    mock_release()
    mock_pages(page([record(1)], 2), page([record(2)], 2, release="2026-12-08"))
    with pytest.raises(fetch.FetchError, match="published new data"):
        run(tmp_path)
    assert not (tmp_path / RELEASE / "FYA").exists()


@responses.activate
def test_unfinished_folder_is_refused_without_force(tmp_path):
    (tmp_path / RELEASE / "FYA").mkdir(parents=True)
    mock_release()
    with pytest.raises(fetch.FetchError, match="unfinished download"):
        run(tmp_path)


@responses.activate
def test_force_replaces_but_keeps_the_old_download(tmp_path):
    mock_release()
    mock_pages(page([record(1)], 1))
    run(tmp_path)
    assert run(tmp_path, force=True) == {"FYA": "fetched"}
    assert (tmp_path / RELEASE / "FYA" / "manifest.json").exists()
    assert len(list((tmp_path / RELEASE).glob("FYA.replaced-*"))) == 1


def test_unknown_code_is_refused():
    with pytest.raises(SystemExit, match="Not in config/product_codes.toml: ZZZ"):
        fetch.main(["--code", "ZZZ"])
