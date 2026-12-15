"""Turn the raw UDI pages into one clean CSV whose counts match openFDA's exactly.

    python -m device_map.clean

Reads data/raw/<release>/<CODE>/page-*.json for every configured code, builds one row per
(device, configured product code), reconciles every count with data/processed/api_counts.csv,
and only then writes data/processed/devices.csv.gz and data/processed/dataset.json.
"""

import csv
import gzip
import io
import json
import os
import tempfile
from collections.abc import Iterable
from pathlib import Path

import pandas as pd

from device_map import config, settings

COUNTS = settings.PROCESSED_DIR / "api_counts.csv"
DEVICES = settings.PROCESSED_DIR / "devices.csv.gz"
DATASET = settings.PROCESSED_DIR / "dataset.json"
IN_DISTRIBUTION = "In Commercial Distribution"
MAX_BYTES = 50 * 1024 * 1024  # playbook limit for a file kept in Git
# Judgement call from the playbook's decision gate 3, not an established standard.
KIT_SHIFT_THRESHOLD_PP = 2.0

TEXT_COLUMNS = ["di", "brand_name", "company_name", "version_or_model_number", "product_code"]
BOOL_COLUMNS = ["is_single_use", "is_sterile", "is_sterilization_prior_use", "is_kit"]
COLUMNS = [*TEXT_COLUMNS, *BOOL_COLUMNS, "distribution_status", "publish_date"]
COUNT_FIELDS = ("total", "single_use", "not_labelled", "not_stated")


class CleanError(RuntimeError):
    """The data cannot be cleaned or does not reconcile. Nothing is written."""


def to_bool(value: object, field: str = "value", di: str = "?") -> bool | None:
    """Return True, False or None (missing). Anything unexpected is an error.

    Records hold "true"/"false" strings (docs/api-contract.md, question e). A missing or
    empty value stays None and is never read as False (decision D5).
    """
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, str):
        text = value.strip().lower()
        if text == "":
            return None
        if text in ("true", "false"):
            return text == "true"
    raise CleanError(f"Device {di}: unexpected value {value!r} in {field}.")


def _text(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def primary_di(record: dict) -> str:
    """Return the record's one primary identifier, as text (decision D8)."""
    ids = [i.get("id") for i in record.get("identifiers", []) if i.get("type") == "Primary"]
    if len(ids) != 1 or not _text(ids[0]):
        key = record.get("public_device_record_key", "?")
        raise CleanError(f"Record {key}: expected one primary identifier, found {len(ids)}.")
    return _text(ids[0])


def flatten(record: dict, wanted_codes: Iterable[str]) -> list[dict]:
    """Return one row per configured product code that the record carries."""
    di = primary_di(record)
    sterilization = record.get("sterilization") or {}
    base = {
        "di": di,
        "brand_name": _text(record.get("brand_name")),
        "company_name": _text(record.get("company_name")),
        "version_or_model_number": _text(record.get("version_or_model_number")),
        "is_single_use": to_bool(record.get("is_single_use"), "is_single_use", di),
        "is_sterile": to_bool(sterilization.get("is_sterile"), "is_sterile", di),
        "is_sterilization_prior_use": to_bool(
            sterilization.get("is_sterilization_prior_use"), "is_sterilization_prior_use", di
        ),
        "is_kit": to_bool(record.get("is_kit"), "is_kit", di),
        "distribution_status": _text(record.get("commercial_distribution_status")),
        "publish_date": _text(record.get("publish_date")),
    }
    wanted = set(wanted_codes)
    codes = sorted({_text(pc.get("code")) for pc in record.get("product_codes", [])} & wanted)
    return [{**base, "product_code": code} for code in codes]


def to_frame(rows: list[dict]) -> pd.DataFrame:
    """Build the table with nullable types, so a missing value can never become False."""
    frame = pd.DataFrame(rows, columns=COLUMNS)
    for column in COLUMNS:
        frame[column] = frame[column].astype("boolean" if column in BOOL_COLUMNS else "string")
    return frame


def _same(a: object, b: object) -> bool:
    """Equal values, treating two missing values as equal (NA == NA is not True)."""
    if pd.isna(a) or pd.isna(b):
        return bool(pd.isna(a) and pd.isna(b))
    return bool(a == b)


def deduplicate(frame: pd.DataFrame) -> pd.DataFrame:
    """Drop repeated (di, product_code) rows; stop if two copies of one row differ."""
    keys = ["di", "product_code"]
    repeated = frame[frame.duplicated(keys, keep=False)]
    for (di, code), group in repeated.groupby(keys, sort=True):
        distinct = group.drop_duplicates()
        if len(distinct) > 1:
            first, second = distinct.iloc[0], distinct.iloc[1]
            diffs = [
                f"{c}: {first[c]!r} vs {second[c]!r}"
                for c in COLUMNS
                if not _same(first[c], second[c])
            ]
            raise CleanError(f"Device {di}, code {code}: copies differ ({'; '.join(diffs)}).")
    return frame.drop_duplicates(keys).reset_index(drop=True)


def tally(frame: pd.DataFrame) -> dict[str, int]:
    single = frame["is_single_use"]
    return {
        "total": len(frame),
        "single_use": int(single.eq(True).fillna(False).sum()),
        "not_labelled": int(single.eq(False).fillna(False).sum()),
        "not_stated": int(single.isna().sum()),
    }


def populations(frame: pd.DataFrame, code: str) -> dict[str, pd.DataFrame]:
    rows = frame[frame["product_code"] == code]
    in_dist = rows["distribution_status"].eq(IN_DISTRIBUTION).fillna(False)
    return {"all": rows, "in_distribution": rows[in_dist]}


def read_counts(path: Path) -> tuple[str, dict[tuple[str, str], dict[str, int]]]:
    """Return the release date and openFDA's counts keyed by (code, population)."""
    with path.open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    releases = {r["last_updated"] for r in rows}
    if len(releases) != 1:
        raise CleanError(f"{path.name} mixes releases {sorted(releases)}; rerun counts.")
    counts = {(r["code"], r["population"]): {f: int(r[f]) for f in COUNT_FIELDS} for r in rows}
    return releases.pop(), counts


def reconcile(frame: pd.DataFrame, expected: dict, codes: list[str]) -> list[str]:
    """Return every difference from openFDA's counts. An empty list means an exact match."""
    problems = []
    for code in codes:
        for population, subset in populations(frame, code).items():
            api = expected.get((code, population))
            if api is None:
                problems.append(f"{code} {population}: missing from api_counts.csv")
                continue
            ours = tally(subset)
            for field in COUNT_FIELDS:
                if ours[field] != api[field]:
                    problems.append(
                        f"{code} {population} {field}: cleaned {ours[field]}, openFDA {api[field]}"
                    )
    return problems


def load_raw(raw_root: Path, release: str, codes: list[str]) -> list[dict]:
    rows: list[dict] = []
    for code in codes:
        folder = raw_root / release / code
        manifest = folder / "manifest.json"
        if not manifest.exists():
            raise CleanError(f"{code}: no complete download for release {release}; run fetch.")
        if json.loads(manifest.read_text())["last_updated"] != release:
            raise CleanError(f"{code}: download is not from release {release}; run fetch.")
        for page in sorted(folder.glob("page-*.json")):
            for record in json.loads(page.read_text(encoding="utf-8"))["results"]:
                rows.extend(flatten(record, codes))
    return rows


def to_csv_gz(frame: pd.DataFrame) -> bytes:
    """Serialise deterministically: sorted rows, fixed gzip timestamp and no file name."""
    ordered = frame.sort_values(["product_code", "di"], kind="mergesort")
    text = ordered.to_csv(index=False, lineterminator="\n")
    buffer = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=buffer, mtime=0) as handle:
        handle.write(text.encode("utf-8"))
    return buffer.getvalue()


def write_atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def share(counts: dict[str, int]) -> float | None:
    """Single-use share (decision D6), or None when the denominator is zero."""
    denominator = counts["single_use"] + counts["not_labelled"]
    return None if denominator == 0 else counts["single_use"] / denominator


def kit_report(frame: pd.DataFrame, codes: list[str]) -> list[str]:
    """Per code, records on the market: share with and without kits, kits, not stated."""

    def pct(value: float | None) -> str:
        return "n/a" if value is None else f"{value * 100:.1f}%"

    lines = [
        "code\tshare_with_kits\tshare_without_kits\tkits\tnot_stated\tcompanies\tflag",
    ]
    for code in codes:
        on_market = populations(frame, code)["in_distribution"]
        kits = on_market["is_kit"].eq(True).fillna(False)
        with_kits, without_kits = share(tally(on_market)), share(tally(on_market[~kits]))
        shift = (
            None
            if with_kits is None or without_kits is None
            else abs(with_kits - without_kits) * 100
        )
        flag = (
            f"CHANGES BY {shift:.1f} POINTS"
            if shift is not None and shift > KIT_SHIFT_THRESHOLD_PP
            else ""
        )
        lines.append(
            f"{code}\t{pct(with_kits)}\t{pct(without_kits)}\t{int(kits.sum())}\t"
            f"{tally(on_market)['not_stated']}\t{on_market['company_name'].nunique()}\t{flag}"
        )
    return lines


def build(
    raw_root: Path = settings.RAW_DIR,
    counts_path: Path = COUNTS,
    out_dir: Path = settings.PROCESSED_DIR,
    codes: list[str] | None = None,
) -> pd.DataFrame:
    """Clean, reconcile and write. Raise CleanError, writing nothing, if any check fails."""
    codes = codes or [c.code for c in config.load()]
    release, expected = read_counts(counts_path)
    frame = deduplicate(to_frame(load_raw(raw_root, release, codes)))
    problems = reconcile(frame, expected, codes)
    if problems:
        raise CleanError("Counts do not match openFDA:\n  " + "\n  ".join(problems))
    data = to_csv_gz(frame)
    if len(data) > MAX_BYTES:
        raise CleanError(f"devices.csv.gz would be {len(data):,} bytes, over the 50 MB limit.")
    dataset = {
        "last_updated": release,
        "rows": len(frame),
        "unique_devices": int(frame["di"].nunique()),
        "product_codes": codes,
    }
    write_atomic(out_dir / DEVICES.name, data)
    write_atomic(out_dir / DATASET.name, (json.dumps(dataset, indent=2) + "\n").encode())
    return frame


def main() -> None:
    try:
        frame = build()
    except CleanError as exc:
        raise SystemExit(f"Stopped: {exc}") from None
    codes = [c.code for c in config.load()]
    print(f"Reconciled with openFDA: {len(codes)} codes, both populations, exact match.")
    print(f"Wrote {len(frame)} rows ({frame['di'].nunique()} distinct devices).")
    print("\nRecords on the market, by code:")
    print("\n".join(kit_report(frame, codes)))


if __name__ == "__main__":
    main()
