"""Load tests. The first two use the real committed CSV; the rest use altered copies."""

import csv
import gzip
import json

import pytest

from device_map import config, load, queries, settings


def api_counts_on_market() -> dict[str, dict[str, int]]:
    with (settings.PROCESSED_DIR / "api_counts.csv").open(newline="") as handle:
        return {
            r["code"]: {f: int(r[f]) for f in ("total", "single_use", "not_labelled", "not_stated")}
            for r in csv.DictReader(handle)
            if r["population"] == "in_distribution"
        }


def test_real_csv_matches_api_counts(engine):
    # D9 keeps kits in the headline, so no filter sits between the query and openFDA.
    load.load(engine)
    expected = api_counts_on_market()
    with engine.connect() as conn:
        rows = queries.summary(conn)
        assert queries.last_updated(conn) == json.loads(load.DATASET.read_text())["last_updated"]
    assert {r.code for r in rows} == set(expected)
    for r in rows:
        ours = {
            "total": r.total,
            "single_use": r.single_use,
            "not_labelled": r.not_labelled,
            "not_stated": r.not_stated,
        }
        assert ours == expected[r.code], r.code


def test_loading_twice_gives_same_counts(engine):
    first = load.load(engine)
    with engine.connect() as conn:
        before = queries.summary(conn)
    assert load.load(engine) == first
    with engine.connect() as conn:
        assert queries.summary(conn) == before


def test_codes_disagreeing_with_config_are_refused(engine):
    fewer = config.load()[:-1]
    with pytest.raises(load.LoadError, match="Product codes disagree"):
        load.load(engine, codes=fewer)


def test_unexpected_boolean_is_refused(engine, tmp_path):
    with gzip.open(load.DEVICES, "rt", encoding="utf-8", newline="") as handle:
        rows = list(csv.reader(handle))
    rows[1][5] = "yes"  # altered: is_single_use of the first device
    altered = tmp_path / "devices.csv.gz"
    with gzip.open(altered, "wt", encoding="utf-8", newline="") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    with pytest.raises(load.LoadError, match="unexpected value 'yes' in is_single_use"):
        load.load(engine, altered, load.DATASET)


def test_failed_check_leaves_existing_tables_unchanged(engine, tmp_path):
    load.load(engine)
    summary = json.loads(load.DATASET.read_text()) | {"rows": 1}  # altered: wrong row count
    bad = tmp_path / "dataset.json"
    bad.write_text(json.dumps(summary))
    with pytest.raises(load.LoadError, match="Row counts disagree"):
        load.load(engine, load.DEVICES, bad)
    with engine.connect() as conn:
        assert len(queries.summary(conn)) == len(config.load())
