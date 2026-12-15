"""Rebuild the database from data/processed/devices.csv.gz.

    python -m device_map.load            # uses DATABASE_URL, default SQLite data/devices.db

The committed CSV is the only source (D4), so the project's own tables are dropped and
rebuilt in one transaction. No other module drops tables. Uses only the standard library
and SQLAlchemy, because the public image has no pandas.
"""

import csv
import gzip
import json
from collections.abc import Iterable, Iterator
from dataclasses import asdict
from datetime import date
from itertools import islice
from pathlib import Path

import sqlalchemy as sa
from sqlalchemy.engine import Engine

from device_map import config, db, settings

DEVICES = settings.PROCESSED_DIR / "devices.csv.gz"
DATASET = settings.PROCESSED_DIR / "dataset.json"
BATCH = 5000
IN_DISTRIBUTION = "In Commercial Distribution"
DISTRIBUTION_VALUES = {IN_DISTRIBUTION, "Not in Commercial Distribution"}


class LoadError(RuntimeError):
    """The CSV, dataset.json and config disagree. The database is left unchanged."""


def parse_bool(text: str, field: str, di: str) -> bool | None:
    """Read a boolean as written by clean.py: True, False, or empty for not stated."""
    if text == "":
        return None
    if text in ("True", "False"):
        return text == "True"
    raise LoadError(f"Device {di}: unexpected value {text!r} in {field}.")


def read_rows(path: Path) -> tuple[dict[str, dict], list[dict]]:
    """Return devices keyed by di, and (di, code) links, checking each row on the way."""
    devices: dict[str, dict] = {}
    links: list[dict] = []
    with gzip.open(path, "rt", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            di = row["di"]
            if row["distribution_status"] not in DISTRIBUTION_VALUES:
                raise LoadError(f"Device {di}: unknown distribution status.")
            is_kit = parse_bool(row["is_kit"], "is_kit", di)
            if is_kit is None:
                raise LoadError(f"Device {di}: is_kit is missing.")
            record = {
                "di": di,
                "brand_name": row["brand_name"] or None,
                "company_name": row["company_name"] or None,
                "version_or_model_number": row["version_or_model_number"] or None,
                "is_single_use": parse_bool(row["is_single_use"], "is_single_use", di),
                "is_sterile": parse_bool(row["is_sterile"], "is_sterile", di),
                "is_sterilization_prior_use": parse_bool(
                    row["is_sterilization_prior_use"], "is_sterilization_prior_use", di
                ),
                "is_kit": is_kit,
                "in_distribution": row["distribution_status"] == IN_DISTRIBUTION,
                "publish_date": date.fromisoformat(row["publish_date"])
                if row["publish_date"]
                else None,
            }
            # One device appears once per code; its own fields must agree every time.
            if devices.setdefault(di, record) != record:
                raise LoadError(f"Device {di}: rows for different codes disagree.")
            links.append({"di": di, "code": row["product_code"]})
    return devices, links


def batches(rows: Iterable[dict], size: int = BATCH) -> Iterator[list[dict]]:
    iterator = iter(rows)
    while batch := list(islice(iterator, size)):
        yield batch


def load(
    engine: Engine,
    devices_path: Path = DEVICES,
    dataset_path: Path = DATASET,
    codes: tuple[config.ProductCode, ...] | None = None,
) -> dict[str, int]:
    """Check everything, then rebuild the tables in one transaction. Return row counts."""
    codes = codes or config.load()
    summary = json.loads(dataset_path.read_text())
    devices, links = read_rows(devices_path)

    configured = {c.code for c in codes}
    in_csv = {link["code"] for link in links}
    # dataset.json lists the codes clean.py reconciled, including any with zero records,
    # so it must equal the config. The CSV may lack a code only because it has no devices.
    if set(summary["product_codes"]) != configured or not in_csv <= configured:
        raise LoadError(
            "Product codes disagree. Config: "
            f"{sorted(configured)}; CSV: {sorted(in_csv)}; "
            f"dataset.json: {sorted(summary['product_codes'])}."
        )
    if len(devices) != summary["unique_devices"] or len(links) != summary["rows"]:
        raise LoadError(
            f"Row counts disagree with dataset.json: {len(devices)} devices "
            f"(expected {summary['unique_devices']}), {len(links)} code links "
            f"(expected {summary['rows']})."
        )

    with engine.begin() as conn:  # all or nothing
        db.metadata.drop_all(conn)  # only this project's four tables
        db.metadata.create_all(conn)
        conn.execute(db.product_code.insert(), [asdict(c) for c in codes])
        for batch in batches(devices.values()):
            conn.execute(db.device.insert(), batch)
        for batch in batches(links):
            conn.execute(db.device_product_code.insert(), batch)
        conn.execute(
            db.dataset.insert(),
            {"last_updated": summary["last_updated"], "device_count": len(devices)},
        )
        counts = {
            name: conn.execute(sa.select(sa.func.count()).select_from(table)).scalar_one()
            for name, table in (
                ("product_codes", db.product_code),
                ("devices", db.device),
                ("links", db.device_product_code),
            )
        }
        if counts["devices"] != summary["unique_devices"] or counts["links"] != summary["rows"]:
            raise LoadError(f"Database counts {counts} disagree with dataset.json.")
    return counts


def main() -> None:
    engine = db.make_engine()
    try:
        counts = load(engine)
    except LoadError as exc:
        raise SystemExit(f"Stopped: {exc}") from None
    print(
        f"Loaded {counts['devices']} devices, {counts['links']} device-code links and "
        f"{counts['product_codes']} product codes into {engine.url.get_backend_name()}."
    )


if __name__ == "__main__":
    main()
