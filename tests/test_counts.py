"""Offline tests for the reference counts. HTTP is mocked; files go to pytest's tmp_path.

Response bodies are minimal, synthetic and shaped like those in docs/api-contract.md.
"""

import json

import pytest
import responses
from responses import matchers

from device_map import counts, openfda

RELEASE = "2026-12-01"
NOT_FOUND = {"error": {"code": "NOT_FOUND", "message": "No matches found!"}}


def meta(total, release=RELEASE):
    return {"meta": {"last_updated": release, "results": {"total": total}}, "results": [{}]}


def write_manifest(raw_root, code="FYA", release=RELEASE):
    folder = raw_root / release / code
    folder.mkdir(parents=True)
    (folder / "manifest.json").write_text(json.dumps({"code": code, "last_updated": release}))


def mock_release(release=RELEASE):
    responses.get(
        openfda.BASE, json=meta(999, release), match=[matchers.query_param_matcher({"limit": "1"})]
    )


def mock_population(population, total, terms, release=RELEASE, code="FYA"):
    search = counts.search_for(code, population)
    if total is None:
        responses.get(
            openfda.BASE,
            status=404,
            json=NOT_FOUND,
            match=[matchers.query_param_matcher({"search": search, "limit": "1"})],
        )
    else:
        responses.get(
            openfda.BASE,
            json=meta(total, release),
            match=[matchers.query_param_matcher({"search": search, "limit": "1"})],
        )
    count_match = [matchers.query_param_matcher({"search": search, "count": "is_single_use"})]
    if terms is None:
        responses.get(openfda.BASE, status=404, json=NOT_FOUND, match=count_match)
    else:
        results = [{"term": t, "count": n} for t, n in terms]
        responses.get(openfda.BASE, json={"meta": {}, "results": results}, match=count_match)


def run(tmp_path):
    return counts.run(
        ["FYA"],
        raw_root=tmp_path / "raw",
        output=tmp_path / "api_counts.csv",
        s=openfda.session(None, backoff=0),
    )


@responses.activate
def test_normal_run_writes_sorted_csv(tmp_path):
    write_manifest(tmp_path / "raw")
    mock_release()
    mock_population("all", 10, [(1, 6), (0, 3)])
    mock_population("in_distribution", 8, [(0, 2), (1, 5)])
    rows = run(tmp_path)
    assert rows[0] == counts.Row("FYA", "all", 10, 6, 3, 1, RELEASE)
    assert rows[1] == counts.Row("FYA", "in_distribution", 8, 5, 2, 1, RELEASE)
    assert (tmp_path / "api_counts.csv").read_text().splitlines() == [
        "code,population,total,single_use,not_labelled,not_stated,last_updated",
        f"FYA,all,10,6,3,1,{RELEASE}",
        f"FYA,in_distribution,8,5,2,1,{RELEASE}",
    ]


@responses.activate
def test_no_matches_gives_zero_row(tmp_path):
    write_manifest(tmp_path / "raw")
    mock_release()
    mock_population("all", 4, [(1, 4)])
    mock_population("in_distribution", None, None)
    rows = run(tmp_path)
    assert rows[1] == counts.Row("FYA", "in_distribution", 0, 0, 0, 0, RELEASE)


@pytest.mark.parametrize("term", ["true", "false", "1", True, 1.0, 2, None])
def test_unknown_spelling_is_rejected(term):
    with pytest.raises(counts.CountsError, match="Unexpected is_single_use count term"):
        counts.term_to_bool(term)


def test_observed_spellings_convert():
    assert counts.term_to_bool(1) is True
    assert counts.term_to_bool(0) is False


@responses.activate
def test_unknown_spelling_stops_run_and_writes_nothing(tmp_path):
    write_manifest(tmp_path / "raw")
    mock_release()
    mock_population("all", 10, [("true", 6), ("false", 4)])
    with pytest.raises(counts.CountsError, match="Unexpected"):
        run(tmp_path)
    assert not (tmp_path / "api_counts.csv").exists()


@responses.activate
def test_negative_remainder_is_an_error(tmp_path):
    write_manifest(tmp_path / "raw")
    mock_release()
    mock_population("all", 5, [(1, 4), (0, 3)])
    with pytest.raises(counts.CountsError, match="exceeds total 5"):
        run(tmp_path)
    assert not (tmp_path / "api_counts.csv").exists()


@responses.activate
def test_download_from_another_release_stops_the_run(tmp_path):
    write_manifest(tmp_path / "raw", release="2026-11-24")
    mock_release()
    with pytest.raises(counts.CountsError, match="no complete download for openFDA release"):
        run(tmp_path)
    # Only the release check was made; no counts were requested.
    assert len(responses.calls) == 1


@responses.activate
def test_release_changing_mid_run_stops_the_run(tmp_path):
    write_manifest(tmp_path / "raw")
    mock_release()
    mock_population("all", 10, [(1, 10)], release="2026-12-08")
    with pytest.raises(counts.CountsError, match="Run `python -m device_map.fetch` again"):
        run(tmp_path)
    assert not (tmp_path / "api_counts.csv").exists()
