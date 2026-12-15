"""The project's questions as SQL that runs unchanged on SQLite and PostgreSQL.

Every value is a bound parameter; no SQL is built from input.
"""

from dataclasses import dataclass

import sqlalchemy as sa
from sqlalchemy.engine import Connection

# Records on the market only (D6). The distribution filter sits in the JOIN, not in WHERE,
# so a code with no current devices still appears with zeros. Kits are included (D9).
SUMMARY_SQL = sa.text(
    """
    SELECT pc.code, pc.name, pc.family, pc.role,
      COUNT(d.di) AS total,
      COALESCE(SUM(CASE WHEN d.is_single_use THEN 1 ELSE 0 END), 0) AS single_use,
      COALESCE(SUM(CASE WHEN NOT d.is_single_use THEN 1 ELSE 0 END), 0) AS not_labelled,
      COALESCE(SUM(CASE WHEN d.di IS NOT NULL AND d.is_single_use IS NULL THEN 1 ELSE 0 END), 0)
        AS not_stated,
      COALESCE(SUM(CASE WHEN d.is_kit THEN 1 ELSE 0 END), 0) AS kits,
      COUNT(DISTINCT d.company_name) AS companies,
      COUNT(DISTINCT CASE WHEN NOT d.is_single_use THEN d.company_name END)
        AS companies_not_labelled
    FROM product_code pc
    LEFT JOIN device_product_code x ON x.code = pc.code
    LEFT JOIN device d ON d.di = x.di AND d.in_distribution
    GROUP BY pc.code, pc.name, pc.family, pc.role
    ORDER BY pc.family, pc.role, pc.code
    """
)

# One row per brand and company, so twenty sizes of one product do not fill the list.
EXAMPLES_SQL = sa.text(
    """
    SELECT d.brand_name, d.company_name, MIN(d.di) AS example_di, COUNT(*) AS records,
           COUNT(*) OVER () AS total_groups
    FROM device d JOIN device_product_code x ON x.di = d.di
    WHERE x.code = :code AND d.in_distribution AND d.is_single_use = :flag
    GROUP BY d.brand_name, d.company_name
    ORDER BY d.company_name, d.brand_name
    LIMIT :limit
    """
)


@dataclass(frozen=True)
class CodeSummary:
    code: str
    name: str
    family: str
    role: str
    total: int
    single_use: int
    not_labelled: int
    not_stated: int
    kits: int
    companies: int
    companies_not_labelled: int

    @property
    def single_use_share(self) -> float | None:
        """single_use / (single_use + not_labelled), unrounded; None if that sum is zero."""
        denominator = self.single_use + self.not_labelled
        return None if denominator == 0 else self.single_use / denominator


@dataclass(frozen=True)
class Example:
    brand_name: str | None
    company_name: str | None
    example_di: str
    records: int


def summary(conn: Connection) -> list[CodeSummary]:
    """Single-use figures for every configured code, records on the market only."""
    return [CodeSummary(**row._mapping) for row in conn.execute(SUMMARY_SQL)]


def examples(
    conn: Connection, code: str, single_use: bool, limit: int = 20
) -> tuple[list[Example], int]:
    """Example products for a code, grouped by brand and company. Return them and the
    total number of groups (which can exceed the limit)."""
    rows = conn.execute(EXAMPLES_SQL, {"code": code, "flag": single_use, "limit": limit}).all()
    total_groups = rows[0].total_groups if rows else 0
    items = [Example(r.brand_name, r.company_name, r.example_di, r.records) for r in rows]
    return items, total_groups


def last_updated(conn: Connection) -> str | None:
    return conn.execute(sa.text("SELECT last_updated FROM dataset")).scalar_one_or_none()
