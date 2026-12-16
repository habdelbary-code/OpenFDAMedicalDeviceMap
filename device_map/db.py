"""Database tables (SQLAlchemy Core) and engine creation, shared by SQLite and PostgreSQL."""

from pathlib import Path

import sqlalchemy as sa
from sqlalchemy.engine import Engine

from device_map import settings

metadata = sa.MetaData()

product_code = sa.Table(
    "product_code",
    metadata,
    sa.Column("code", sa.String(3), primary_key=True),
    sa.Column("name", sa.Text, nullable=False),
    sa.Column("family", sa.Text, nullable=False),
    sa.Column("role", sa.String(16), nullable=False),
    sa.Column("regulation_number", sa.Text, nullable=False),  # empty when unclassified
    sa.Column("device_class", sa.Text, nullable=False),
)

device = sa.Table(
    "device",
    metadata,
    sa.Column("di", sa.Text, primary_key=True),  # text: leading zeros matter (D8)
    sa.Column("brand_name", sa.Text),
    sa.Column("company_name", sa.Text),
    sa.Column("version_or_model_number", sa.Text),
    # Null means "not stated" and is never read as false (D5).
    sa.Column("is_single_use", sa.Boolean, nullable=True),
    sa.Column("is_sterile", sa.Boolean, nullable=True),
    sa.Column("is_sterilization_prior_use", sa.Boolean, nullable=True),
    sa.Column("is_kit", sa.Boolean, nullable=False),
    sa.Column("in_distribution", sa.Boolean, nullable=False),
    sa.Column("publish_date", sa.Date),
)

# A device can carry several product codes, so codes live in a join table.
device_product_code = sa.Table(
    "device_product_code",
    metadata,
    sa.Column("di", sa.Text, sa.ForeignKey("device.di"), primary_key=True),
    sa.Column("code", sa.String(3), sa.ForeignKey("product_code.code"), primary_key=True),
    sa.Index("ix_device_product_code_code", "code"),
)

dataset = sa.Table(
    "dataset",
    metadata,
    sa.Column("last_updated", sa.Text, nullable=False),
    sa.Column("device_count", sa.Integer, nullable=False),
)


def _enable_sqlite_foreign_keys(dbapi_connection, _record) -> None:
    # SQLite ignores foreign keys unless each connection asks for them.
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def make_engine(url: str | None = None) -> Engine:
    """Create an engine for DATABASE_URL (default: SQLite at data/devices.db)."""
    url = url or settings.database_url()
    parsed = sa.engine.make_url(url)
    # A "file:" URI (uri=true) names an existing file, opened read-only in the public image;
    # only a plain path may need its folder created.
    plain_path = parsed.query.get("uri") != "true"
    if (
        parsed.get_backend_name() == "sqlite"
        and plain_path
        and parsed.database not in (None, "", ":memory:")
    ):
        Path(parsed.database).parent.mkdir(parents=True, exist_ok=True)
    engine = sa.create_engine(url)
    if parsed.get_backend_name() == "sqlite":
        sa.event.listen(engine, "connect", _enable_sqlite_foreign_keys)
    return engine
