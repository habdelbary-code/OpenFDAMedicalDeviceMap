"""The project's questions as SQL that runs unchanged on SQLite and PostgreSQL.

Every value is a bound parameter; no SQL is built from input.
"""

from dataclasses import dataclass
from datetime import date

import sqlalchemy as sa
from sqlalchemy.engine import Connection

from device_map import db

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


# --- Per-code breakdowns for the dashboard ---------------------------------------------

# One row per company, records on the market only (D6). Missing values stay "not stated".
COMPANIES_SQL = sa.text(
    """
    SELECT d.company_name,
      COUNT(*) AS records,
      SUM(CASE WHEN d.is_single_use THEN 1 ELSE 0 END) AS single_use,
      SUM(CASE WHEN NOT d.is_single_use THEN 1 ELSE 0 END) AS not_labelled,
      SUM(CASE WHEN d.is_single_use IS NULL THEN 1 ELSE 0 END) AS not_stated,
      COUNT(*) OVER () AS total_companies
    FROM device d JOIN device_product_code x ON x.di = d.di
    WHERE x.code = :code AND d.in_distribution
    GROUP BY d.company_name
    ORDER BY COUNT(*) DESC, d.company_name
    LIMIT :limit
    """
)


@dataclass(frozen=True)
class Company:
    company_name: str | None
    records: int
    single_use: int
    not_labelled: int
    not_stated: int


def companies(conn: Connection, code: str, limit: int = 10) -> tuple[list[Company], int]:
    """Companies with the most records on the market for a code, and how many there are."""
    rows = conn.execute(COMPANIES_SQL, {"code": code, "limit": limit}).all()
    total = rows[0].total_companies if rows else 0
    items = [
        Company(r.company_name, r.records, r.single_use, r.not_labelled, r.not_stated) for r in rows
    ]
    return items, total


# Columns a visitor may sort records by. Anything else is refused before it reaches SQL.
RECORD_SORTS = {
    "brand": db.device.c.brand_name,
    "company": db.device.c.company_name,
    "model": db.device.c.version_or_model_number,
    "published": db.device.c.publish_date,
}
# "not_stated" selects missing values; it is never folded into "not_labelled" (D5).
LABEL_CONDITIONS = {
    "single_use": db.device.c.is_single_use.is_(True),
    "not_labelled": db.device.c.is_single_use.is_(False),
    "not_stated": db.device.c.is_single_use.is_(None),
}


@dataclass(frozen=True)
class RecordFilter:
    text: str | None = None  # matched against brand, company, model and identifier
    label: str | None = None  # a key of LABEL_CONDITIONS
    kit: bool | None = None
    company: str | None = None  # exact company name
    published_from: date | None = None
    published_to: date | None = None


@dataclass(frozen=True)
class Record:
    di: str
    brand_name: str | None
    company_name: str | None
    version_or_model_number: str | None
    is_single_use: bool | None
    is_sterile: bool | None
    is_sterilization_prior_use: bool | None
    is_kit: bool
    publish_date: date | None


def records(
    conn: Connection,
    code: str,
    where: RecordFilter,
    sort: str = "brand",
    descending: bool = False,
    page: int = 1,
    per_page: int = 25,
) -> tuple[list[Record], int]:
    """One page of a code's records on the market, and the number that match the filter."""
    d, x = db.device, db.device_product_code
    conditions = [x.c.code == code, d.c.in_distribution]
    if where.text:
        conditions.append(
            sa.or_(
                *(
                    column.icontains(where.text, autoescape=True)
                    for column in (d.c.brand_name, d.c.company_name, d.c.version_or_model_number)
                ),
                d.c.di.contains(where.text, autoescape=True),
            )
        )
    if where.label is not None:
        conditions.append(LABEL_CONDITIONS[where.label])
    if where.kit is not None:
        conditions.append(d.c.is_kit.is_(where.kit))
    if where.company is not None:
        conditions.append(d.c.company_name == where.company)
    if where.published_from is not None:
        conditions.append(d.c.publish_date >= where.published_from)
    if where.published_to is not None:
        conditions.append(d.c.publish_date <= where.published_to)

    joined = d.join(x, x.c.di == d.c.di)
    total = conn.execute(sa.select(sa.func.count()).select_from(joined).where(*conditions))
    total = total.scalar_one()

    column = RECORD_SORTS[sort]
    # SQLite and PostgreSQL place nulls differently, so put them last explicitly.
    order = [column.is_(None), column.desc() if descending else column.asc(), d.c.di]
    query = (
        sa.select(*(getattr(d.c, f) for f in Record.__dataclass_fields__))
        .select_from(joined)
        .where(*conditions)
        .order_by(*order)
        .limit(per_page)
        .offset((page - 1) * per_page)
    )
    items = [Record(**row._mapping) for row in conn.execute(query)]
    return items, total
