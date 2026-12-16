"""Query tests on a small SYNTHETIC dataset made for the test. Not real devices.

Code AAA: mixed values, one not stated, one discontinued device, one kit.
Code BBB: shares device 0000000000006 with AAA.
Code CCC: no devices at all.
"""

import pytest
import sqlalchemy as sa

from device_map import queries
from tests.synthetic import load_synthetic


@pytest.fixture
def conn(engine, tmp_path):
    load_synthetic(engine, tmp_path)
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


def test_text_sorts_byte_by_byte(engine):
    """Both databases must order names alike, or a shortened list differs between them.
    PostgreSQL does this only when created with --locale=C (compose.yaml, ci.yml)."""
    values = ["a", "T-180 S", "B", "T-180  S", "É"]
    union = " UNION ALL ".join(f"SELECT :v{i} AS x" for i in range(len(values)))
    sql = sa.text(f"SELECT x FROM ({union}) AS t ORDER BY x")  # noqa: S608 - fixed text
    with engine.connect() as conn:
        rows = conn.execute(sql, {f"v{i}": v for i, v in enumerate(values)}).scalars().all()
    assert rows == sorted(values, key=lambda v: v.encode())
