"""Load and check config/product_codes.toml, the list of product codes the app studies."""

import re
import tomllib
from dataclasses import dataclass, fields
from pathlib import Path

from device_map import settings

CONFIG_PATH = settings.CONFIG_DIR / "product_codes.toml"
ROLES = frozenset({"original", "reprocessed"})
CODE_PATTERN = re.compile(r"[A-Z]{3}")


class ConfigError(ValueError):
    """The product code file is malformed."""


@dataclass(frozen=True)
class ProductCode:
    code: str
    family: str
    role: str
    name: str
    regulation_number: str
    device_class: str


FIELD_NAMES = tuple(f.name for f in fields(ProductCode))


def parse(data: dict) -> tuple[ProductCode, ...]:
    """Check every entry and return them in file order. Raise ConfigError naming the entry."""
    entries = data.get("product_code")
    if not isinstance(entries, list) or not entries:
        raise ConfigError("No [[product_code]] entries found.")
    seen: set[str] = set()
    result = []
    for number, entry in enumerate(entries, start=1):
        label = f"Entry {number} ({entry.get('code', 'no code')!r})"
        missing = [name for name in FIELD_NAMES if name not in entry]
        unknown = sorted(set(entry) - set(FIELD_NAMES))
        if missing:
            raise ConfigError(f"{label}: missing {', '.join(missing)}.")
        if unknown:
            raise ConfigError(f"{label}: unknown key {', '.join(unknown)}.")
        if not all(isinstance(entry[name], str) for name in FIELD_NAMES):
            raise ConfigError(f"{label}: every value must be text.")
        if not CODE_PATTERN.fullmatch(entry["code"]):
            raise ConfigError(f"{label}: code must be three capital letters.")
        if entry["code"] in seen:
            raise ConfigError(f"{label}: duplicate code.")
        if entry["role"] not in ROLES:
            raise ConfigError(f"{label}: role must be one of {sorted(ROLES)}.")
        if not entry["name"].strip():
            raise ConfigError(f"{label}: name is empty.")
        if not entry["family"].strip():
            raise ConfigError(f"{label}: family is empty.")
        seen.add(entry["code"])
        result.append(ProductCode(**{name: entry[name] for name in FIELD_NAMES}))
    return tuple(result)


def load(path: Path = CONFIG_PATH) -> tuple[ProductCode, ...]:
    with path.open("rb") as handle:
        return parse(tomllib.load(handle))
