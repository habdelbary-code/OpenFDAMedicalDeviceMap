"""Tests for cleaning and reconciliation.

Records come from tests/fixtures/udi_sample.json (real FYA records). Edge cases use small
altered copies of those records; each test that alters one says how.
"""

import copy
import csv
import gzip
import io
import json
from pathlib import Path

import pandas as pd
import pytest

from device_map import clean

FIXTURE = Path(__file__).parent / "fixtures" / "udi_sample.json"
DATA = json.loads(FIXTURE.read_text(encoding="utf-8"))
RECORDS = dict(zip(DATA["cases"], DATA["results"], strict=True))
RELEASE = "2026-12-01"
CODES = ["FYA", "KKX"]


def real(case: str) -> dict:
    return copy.deepcopy(RECORDS[case])


# --- to_bool -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("true", True),
        ("false", False),
        ("TRUE", True),
        (" False ", False),
        (True, True),
        (False, False),
        (None, None),
        ("", None),
        ("  ", None),
    ],
)
def test_to_bool_accepts(value, expected):
    assert clean.to_bool(value) is expected


@pytest.mark.parametrize("value", ["yes", "1", 1, 0, "t", [], "N"])
def test_to_bool_rejects_unexpected_values(value):
    with pytest.raises(clean.CleanError, match="unexpected value"):
        clean.to_bool(value, "is_single_use", "0001")


# --- flatten -------------------------------------------------------------------------


def test_flatten_real_record():
    (row,) = clean.flatten(real("single-use, in distribution"), CODES)
    assert row["di"] == "04710415369345"
    assert row["product_code"] == "FYA"
    assert row["is_single_use"] is True
    assert row["is_kit"] is False
    assert row["distribution_status"] == "In Commercial Distribution"


def test_several_codes_give_one_row_per_configured_code():
    rows = clean.flatten(real("four product codes"), CODES)  # carries LRO, KKX, FYA, FXX
    assert [r["product_code"] for r in rows] == ["FYA", "KKX"]
    assert rows[0]["di"] == rows[1]["di"]


def test_leading_zero_is_kept_as_text():
    (row,) = clean.flatten(real("primary DI with leading zero"), CODES)
    assert row["di"] == "00850038889043"
    frame = clean.to_frame([row])
    assert frame["di"].dtype == "string"
    text = gzip.decompress(clean.to_csv_gz(frame)).decode()
    assert next(csv.DictReader(io.StringIO(text)))["di"] == "00850038889043"


def test_missing_version_stays_missing():
    (row,) = clean.flatten(real("no version_or_model_number"), CODES)
    assert row["version_or_model_number"] is None


def test_missing_sterilization_block_gives_none():
    record = real("single-use, in distribution")
    del record["sterilization"]  # altered: block removed
    (row,) = clean.flatten(record, CODES)
    assert row["is_sterile"] is None
    assert row["is_sterilization_prior_use"] is None


def test_missing_single_use_is_not_stated_never_false():
    record = real("single-use, in distribution")
    del record["is_single_use"]  # altered: field removed
    frame = clean.to_frame(clean.flatten(record, CODES))
    assert frame["is_single_use"].isna().all()
    assert clean.tally(frame) == {"total": 1, "single_use": 0, "not_labelled": 0, "not_stated": 1}


def test_whitespace_trimmed_but_names_otherwise_unchanged():
    record = real("single-use, in distribution")
    record["brand_name"] = "  " + record["brand_name"] + " "  # altered: padding added
    (row,) = clean.flatten(record, CODES)
    assert row["brand_name"] == RECORDS["single-use, in distribution"]["brand_name"].strip()


def test_unexpected_boolean_names_the_device_and_field():
    record = real("single-use, in distribution")
    record["is_kit"] = "maybe"  # altered: invalid value
    with pytest.raises(clean.CleanError, match="Device 04710415369345: .* in is_kit"):
        clean.flatten(record, CODES)


# --- duplicates ----------------------------------------------------------------------


def test_identical_duplicate_is_removed():
    rows = clean.flatten(real("kit, single-use"), CODES) * 2
    frame = clean.deduplicate(clean.to_frame(rows))
    assert sorted(frame["product_code"]) == ["FYA", "KKX"]


def test_conflicting_duplicate_is_an_error():
    original = real("kit, single-use")
    changed = real("kit, single-use")
    changed["brand_name"] = "Different brand"  # altered: second copy disagrees
    rows = clean.flatten(original, ["FYA"]) + clean.flatten(changed, ["FYA"])
    with pytest.raises(clean.CleanError, match="copies differ \\(brand_name:"):
        clean.deduplicate(clean.to_frame(rows))


# --- end to end ----------------------------------------------------------------------


def expected_counts(records: list[dict], code: str) -> dict[str, dict[str, int]]:
    """Count straight from the JSON, independently of clean.py's pandas code."""
    result = {}
    for population in ("all", "in_distribution"):
        chosen = [
            r
            for r in records
            if code in {p["code"] for p in r["product_codes"]}
            and (
                population == "all"
                or r["commercial_distribution_status"] == "In Commercial Distribution"
            )
        ]
        values = [r.get("is_single_use") for r in chosen]
        result[population] = {
            "total": len(chosen),
            "single_use": values.count("true"),
            "not_labelled": values.count("false"),
            "not_stated": sum(v not in ("true", "false") for v in values),
        }
    return result


def setup_raw(tmp_path: Path, records: list[dict], counts_override=None) -> tuple[Path, Path]:
    """Lay out raw pages as fetch does, and an api_counts.csv that matches them."""
    raw = tmp_path / "raw"
    by_code = {
        code: [r for r in records if code in {p["code"] for p in r["product_codes"]}]
        for code in CODES
    }
    for code, chosen in by_code.items():
        folder = raw / RELEASE / code
        folder.mkdir(parents=True)
        (folder / "page-0001.json").write_text(json.dumps({"results": chosen}))
        (folder / "manifest.json").write_text(json.dumps({"last_updated": RELEASE}))
    counts_path = tmp_path / "api_counts.csv"
    with counts_path.open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["code", "population", *clean.COUNT_FIELDS, "last_updated"])
        for code in CODES:
            for population, c in expected_counts(records, code).items():
                if counts_override and (code, population) in counts_override:
                    c = c | counts_override[(code, population)]
                writer.writerow([code, population, *(c[f] for f in clean.COUNT_FIELDS), RELEASE])
    return raw, counts_path


def build(tmp_path, records, counts_override=None):
    raw, counts_path = setup_raw(tmp_path, records, counts_override)
    out = tmp_path / "out"
    return clean.build(raw, counts_path, out, CODES), out


def test_build_reconciles_and_writes(tmp_path):
    records = list(RECORDS.values())
    frame, out = build(tmp_path, records)
    # 9 FYA rows; two of the devices also carry KKX, and appear in both downloads.
    assert len(frame) == 11
    assert frame.duplicated(["di", "product_code"]).sum() == 0
    dataset = json.loads((out / "dataset.json").read_text())
    assert dataset == {
        "last_updated": RELEASE,
        "rows": 11,
        "unique_devices": 9,
        "product_codes": CODES,
    }
    written = pd.read_csv(out / "devices.csv.gz", dtype=str, keep_default_na=False)
    assert list(written.columns) == clean.COLUMNS
    assert list(written["product_code"]) == sorted(written["product_code"])


def test_same_input_gives_identical_file(tmp_path):
    records = list(RECORDS.values())
    _, out = build(tmp_path / "a", records)
    _, again = build(tmp_path / "b", records)
    assert (out / "devices.csv.gz").read_bytes() == (again / "devices.csv.gz").read_bytes()


def test_reconciliation_failure_writes_nothing(tmp_path):
    records = list(RECORDS.values())
    with pytest.raises(clean.CleanError, match="FYA all single_use: cleaned 6, openFDA 7"):
        build(tmp_path, records, counts_override={("FYA", "all"): {"single_use": 7}})
    assert not (tmp_path / "out").exists()


def test_missing_value_reconciles_as_not_stated(tmp_path):
    records = list(RECORDS.values())
    records[0] = copy.deepcopy(records[0])
    del records[0]["is_single_use"]  # altered: field removed
    frame, _ = build(tmp_path, records)
    assert clean.tally(frame[frame["product_code"] == "FYA"])["not_stated"] == 1


def test_share_is_none_when_denominator_is_zero():
    assert clean.share({"single_use": 0, "not_labelled": 0}) is None
    assert clean.share({"single_use": 1, "not_labelled": 3}) == 0.25
