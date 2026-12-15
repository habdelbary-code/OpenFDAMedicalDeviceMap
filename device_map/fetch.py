"""Download every UDI record for the configured product codes and prove nothing is missing.

    python -m device_map.fetch                # every code in config/product_codes.toml
    python -m device_map.fetch --code QGX     # one code (repeat --code for more)
    python -m device_map.fetch --force        # replace codes that are already complete

Pages are saved exactly as received under data/raw/<last_updated>/<CODE>/. A code is
complete only when manifest.json exists, and that file is written only after the number
of distinct primary identifiers equals meta.results.total (decision D8).
"""

import argparse
import json
import os
import tempfile
from datetime import UTC, datetime
from pathlib import Path

import requests

from device_map import config, openfda, settings

MANIFEST = "manifest.json"


class FetchError(RuntimeError):
    """The download cannot be trusted. Nothing is marked complete."""


def write_atomic(path: Path, data: bytes) -> None:
    """Write to a temporary file in the same folder, then rename it into place."""
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def current_last_updated(s: requests.Session) -> str:
    """Ask openFDA which data release it is serving (one small request)."""
    response = openfda.get(s, openfda.BASE, params={"limit": 1})
    if response is None:
        raise FetchError("openFDA returned no UDI records at all.")
    return response.json()["meta"]["last_updated"]


def primary_id(record: dict) -> str | None:
    ids = [i.get("id") for i in record.get("identifiers", []) if i.get("type") == "Primary"]
    return ids[0] if len(ids) == 1 else None


def check_complete(code: str, total: int, records: int, primary: set, keys: set) -> None:
    """Raise FetchError unless every count agrees with meta.results.total."""
    counts = {
        "records received": records,
        "distinct primary identifiers": len(primary - {None}),
        "distinct public_device_record_key": len(keys - {None}),
    }
    wrong = {name: n for name, n in counts.items() if n != total}
    if wrong:
        found = ", ".join(f"{name} {n}" for name, n in wrong.items())
        raise FetchError(f"{code}: incomplete download. meta.results.total is {total}; {found}.")


def fetch_code(
    s: requests.Session, code: str, last_updated: str, raw_root: Path, *, force: bool, pause: float
) -> str:
    """Download one code. Return "skipped" or "fetched"; raise FetchError on any doubt."""
    target = raw_root / last_updated / code
    if (target / MANIFEST).exists() and not force:
        print(f"{code}: already complete for {last_updated}; skipped (use --force to replace).")
        return "skipped"
    if target.exists() and not force:
        raise FetchError(
            f"{code}: {target} holds an unfinished download. Inspect it, then rerun with --force."
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(dir=target.parent, prefix=f".{code}.partial-"))

    total, records, page_no = 0, 0, 0
    primary: set[str | None] = set()
    keys: set[str | None] = set()
    for page in openfda.pages(s, openfda.code_search(code), pause=pause):
        meta = page.data["meta"]
        if meta["last_updated"] != last_updated:
            raise FetchError(
                f"openFDA published new data during the run ({last_updated} became "
                f"{meta['last_updated']}). Restart the run so every code comes from one release."
            )
        page_no += 1
        total = meta["results"]["total"]
        results = page.data["results"]
        records += len(results)
        primary.update(primary_id(r) for r in results)
        keys.update(r.get("public_device_record_key") for r in results)
        write_atomic(work / f"page-{page_no:04d}.json", page.raw)
        print(f"{code}: page {page_no}, {records} records so far, total {total}")

    check_complete(code, total, records, primary, keys)
    manifest = {
        "code": code,
        "last_updated": last_updated,
        "total": total,
        "pages": page_no,
        "fetched_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    write_atomic(work / MANIFEST, (json.dumps(manifest, indent=2) + "\n").encode())
    if target.exists():  # --force: keep the old download beside the new one, never delete it
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        target.rename(target.with_name(f"{code}.replaced-{stamp}"))
    work.rename(target)
    print(f"{code}: complete, {total} records in {page_no} page{'' if page_no == 1 else 's'}.")
    return "fetched"


def run(
    codes: list[str],
    raw_root: Path = settings.RAW_DIR,
    *,
    force: bool = False,
    s: requests.Session | None = None,
    pause: float = openfda.PAUSE,
) -> dict[str, str]:
    s = s or openfda.session(settings.openfda_api_key())
    last_updated = current_last_updated(s)
    print(f"openFDA data release: {last_updated}")
    return {
        code: fetch_code(s, code, last_updated, raw_root, force=force, pause=pause)
        for code in codes
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Download UDI records for configured codes.")
    parser.add_argument("--code", action="append", help="a configured product code")
    parser.add_argument("--force", action="store_true", help="replace complete downloads")
    args = parser.parse_args(argv)

    configured = [c.code for c in config.load()]
    codes = args.code or configured
    unknown = sorted(set(codes) - set(configured))
    if unknown:
        raise SystemExit(f"Not in config/product_codes.toml: {', '.join(unknown)}")
    if settings.openfda_api_key() is None:
        raise SystemExit("OPENFDA_API_KEY is not set. Add it to the settings file first.")
    try:
        run(codes, force=args.force)
    except (FetchError, openfda.OpenFDAError) as exc:
        raise SystemExit(f"Stopped: {exc}") from None


if __name__ == "__main__":
    main()
