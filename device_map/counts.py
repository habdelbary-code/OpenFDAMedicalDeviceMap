"""Reference counts computed by openFDA itself, to check the cleaned data against.

    python -m device_map.counts

For each configured code and two populations (all records, and records "In Commercial
Distribution"), records openFDA's total and its count=is_single_use split. Writes
data/processed/api_counts.csv only after every row has passed its checks.
"""

import csv
import io
import json
import os
import tempfile
from dataclasses import astuple, dataclass, fields
from pathlib import Path

import requests

from device_map import config, openfda, settings

OUTPUT = settings.PROCESSED_DIR / "api_counts.csv"
# .exact is required: the analysed field also matches "Not in Commercial Distribution"
# (docs/api-contract.md, question c).
IN_DISTRIBUTION = 'commercial_distribution_status.exact:"In Commercial Distribution"'
POPULATIONS = ("all", "in_distribution")
# count=is_single_use returns the numbers 1 and 0 (docs/api-contract.md, question c).
OBSERVED_TERMS = {1: True, 0: False}


class CountsError(RuntimeError):
    """The reference counts cannot be trusted. Nothing is written."""


@dataclass(frozen=True)
class Row:
    code: str
    population: str
    total: int
    single_use: int
    not_labelled: int
    not_stated: int
    last_updated: str


def term_to_bool(term: object) -> bool:
    """Convert a count term to True or False. Accept only the spellings observed in Step 3."""
    # Exact type check: True would otherwise pass as 1, and 1.0 compares equal to 1.
    if type(term) is not int or term not in OBSERVED_TERMS:
        raise CountsError(
            f"Unexpected is_single_use count term {term!r}; see docs/api-contract.md."
        )
    return OBSERVED_TERMS[term]


def search_for(code: str, population: str) -> str:
    search = openfda.code_search(code)
    return search if population == "all" else f"{search} AND {IN_DISTRIBUTION}"


def total_and_release(s: requests.Session, search: str) -> tuple[int, str | None]:
    """Return meta.results.total and meta.last_updated; (0, None) when nothing matches."""
    response = openfda.get(s, openfda.BASE, params={"search": search, "limit": 1})
    if response is None:
        return 0, None
    meta = response.json()["meta"]
    return meta["results"]["total"], meta["last_updated"]


def count_row(s: requests.Session, code: str, population: str, release: str) -> Row:
    search = search_for(code, population)
    total, seen_release = total_and_release(s, search)
    if seen_release is not None and seen_release != release:
        raise CountsError(
            f"{code}: openFDA now serves data from {seen_release}, but the raw download is from "
            f"{release}. Run `python -m device_map.fetch` again, then rerun counts."
        )
    split = {True: 0, False: 0}
    seen: set[bool] = set()
    for result in openfda.count(s, search, "is_single_use"):
        value = term_to_bool(result["term"])
        if value in seen:
            raise CountsError(f"{code} {population}: is_single_use term {value} appears twice.")
        seen.add(value)
        split[value] = result["count"]
    not_stated = total - split[True] - split[False]
    if not_stated < 0:
        raise CountsError(
            f"{code} {population}: single-use {split[True]} + not labelled {split[False]} "
            f"exceeds total {total}."
        )
    return Row(code, population, total, split[True], split[False], not_stated, release)


def manifest_release(raw_root: Path, code: str, release: str) -> None:
    """Stop unless a complete download of this code exists for this release."""
    path = raw_root / release / code / "manifest.json"
    if not path.exists():
        raise CountsError(
            f"{code}: no complete download for openFDA release {release}. "
            "Run `python -m device_map.fetch` again, then rerun counts."
        )
    if json.loads(path.read_text())["last_updated"] != release:
        raise CountsError(f"{code}: {path} does not belong to release {release}.")


def to_csv(rows: list[Row]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow([f.name for f in fields(Row)])
    writer.writerows(astuple(r) for r in sorted(rows, key=lambda r: (r.code, r.population)))
    return buffer.getvalue().encode()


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


def run(
    codes: list[str],
    raw_root: Path = settings.RAW_DIR,
    output: Path = OUTPUT,
    s: requests.Session | None = None,
) -> list[Row]:
    s = s or openfda.session(settings.openfda_api_key())
    response = openfda.get(s, openfda.BASE, params={"limit": 1})
    if response is None:
        raise CountsError("openFDA returned no UDI records at all.")
    release = response.json()["meta"]["last_updated"]
    for code in codes:  # check every download before any further request
        manifest_release(raw_root, code, release)
    rows = [count_row(s, code, population, release) for code in codes for population in POPULATIONS]
    write_atomic(output, to_csv(rows))
    return rows


def main() -> None:
    if settings.openfda_api_key() is None:
        raise SystemExit("OPENFDA_API_KEY is not set. Add it to the settings file first.")
    try:
        rows = run([c.code for c in config.load()])
    except (CountsError, openfda.OpenFDAError) as exc:
        raise SystemExit(f"Stopped: {exc}") from None
    print(to_csv(rows).decode().replace(",", "\t"), end="")
    print(f"Written to {OUTPUT.relative_to(settings.PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
