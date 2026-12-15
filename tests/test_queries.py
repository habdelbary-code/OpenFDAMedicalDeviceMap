"""Query tests on a small SYNTHETIC dataset made for the test. Not real devices.

Code AAA: mixed values, one not stated, one discontinued device, one kit.
Code BBB: shares device 0000000000006 with AAA.
Code CCC: no devices at all.
"""

import csv
import gzip
import io
import json

import pytest

from device_map import config, load, queries

COLUMNS = [
    "di", "brand_name", "company_name", "version_or_model_number", "product_code",
    "is_single_use", "is_sterile", "is_sterilization_prior_use", "is_kit",
    "distribution_status", "publish_date",
]  # fmt: skip
ON, OFF = "In Commercial Distribution", "Not in Commercial Distribution"
#        di               brand  company  code   single   kit      status
SYNTHETIC = [
    ("0000000000001", "B1", "SYNTH X", "AAA", "True", "False", ON),
    ("0000000000002", "B1", "SYNTH X", "AAA", "True", "False", ON),
    ("0000000000003", "B2", "SYNTH Y", "AAA", "False", "False", ON),
    ("0000000000004", "B4", "SYNTH Z", "AAA", "", "False", ON),  # not stated
    ("0000000000005", "B5", "SYNTH X", "AAA", "True", "False", OFF),  # discontinued
    ("0000000000006", "B3", "SYNTH Y", "AAA", "False", "True", ON),  # kit, two codes
    ("0000000000006", "B3", "SYNTH Y", "BBB", "False", "True", ON),
    ("0000000000007", "B7", "SYNTH W", "BBB", "True", "False", ON),
]
CODES = (
    config.ProductCode("AAA", "Family A", "original", "Synthetic A", "000.0001", "2"),
    config.ProductCode("BBB", "Family A", "reprocessed", "Synthetic B", "000.0001", "2"),
    config.ProductCode("CCC", "Family B", "original", "Synthetic C", "", "U"),
)


def write_dataset(tmp_path):
    text = io.StringIO()
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(COLUMNS)
    for di, brand, company, code, single, kit, status in SYNTHETIC:
        writer.writerow([di, brand, company, "", code, single, "", "", kit, status, "2020-01-01"])
    devices = tmp_path / "devices.csv.gz"
    devices.write_bytes(gzip.compress(text.getvalue().encode()))
    summary = tmp_path / "dataset.json"
    summary.write_text(
        json.dumps(
            {
                "last_updated": "2000-01-01",
                "rows": len(SYNTHETIC),
                "unique_devices": len({row[0] for row in SYNTHETIC}),
                "product_codes": ["AAA", "BBB", "CCC"],
            }
        )
    )
    return devices, summary


@pytest.fixture
def conn(engine, tmp_path):
    devices, summary = write_dataset(tmp_path)
    load.load(engine, devices, summary, CODES)
    with engine.connect() as connection:
        yield connection


def test_summary_counts(conn):
    rows = {r.code: r for r in queries.summary(conn)}
    assert [r.code for r in queries.summary(conn)] == ["AAA", "BBB", "CCC"]

    aaa = rows["AAA"]
    # Discontinued device 5 is excluded; device 6 (a kit) is included (D9).
    assert (aaa.total, aaa.single_use, aaa.not_labelled, aaa.not_stated) == (5, 2, 2, 1)
    assert aaa.kits == 1
    assert aaa.companies == 3
    assert aaa.companies_not_labelled == 1
    assert aaa.single_use_share == 0.5

    bbb = rows["BBB"]
    assert (bbb.total, bbb.single_use, bbb.not_labelled, bbb.not_stated) == (2, 1, 1, 0)
    assert bbb.role == "reprocessed"


def test_code_with_no_devices_appears_with_zeros(conn):
    ccc = {r.code: r for r in queries.summary(conn)}["CCC"]
    assert (ccc.total, ccc.single_use, ccc.not_labelled, ccc.not_stated, ccc.kits) == (
        0, 0, 0, 0, 0,
    )  # fmt: skip
    assert ccc.companies == 0
    assert ccc.single_use_share is None  # no denominator: never 0


def test_share_is_unrounded():
    row = queries.CodeSummary("X", "n", "f", "original", 3, 1, 2, 0, 0, 1, 1)
    assert row.single_use_share == 1 / 3


def test_examples_group_by_brand_and_company(conn):
    items, total_groups = queries.examples(conn, "AAA", single_use=True)
    # Devices 1 and 2 share brand and company, so they form one group; 5 is discontinued.
    assert total_groups == 1
    assert items == [queries.Example("B1", "SYNTH X", "0000000000001", 2)]


def test_examples_limit_and_total_groups(conn):
    items, total_groups = queries.examples(conn, "AAA", single_use=False, limit=1)
    assert total_groups == 2
    assert [i.brand_name for i in items] == ["B2"]


def test_examples_for_code_without_devices(conn):
    assert queries.examples(conn, "CCC", single_use=True) == ([], 0)


def test_input_is_bound_not_interpolated(conn):
    items, total = queries.examples(conn, "AAA' OR '1'='1", single_use=True)
    assert (items, total) == ([], 0)


def test_leading_zeros_survive(conn):
    items, _ = queries.examples(conn, "BBB", single_use=True)
    assert items[0].example_di == "0000000000007"


def test_last_updated(conn):
    assert queries.last_updated(conn) == "2000-01-01"
