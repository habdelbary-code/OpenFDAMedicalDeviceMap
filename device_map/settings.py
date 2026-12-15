"""Project paths and settings read from the environment.

Settings are read when a function is called, not at import, so tests can change the
environment and each command sees the current value.
"""

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
CONFIG_DIR = PROJECT_ROOT / "config"
DEFAULT_DB_PATH = DATA_DIR / "devices.db"

try:
    from dotenv import load_dotenv
except ImportError:
    # The public image does not install python-dotenv; it takes settings from the environment.
    pass
else:
    # Values already in the environment win over the file.
    load_dotenv(PROJECT_ROOT / ".env", override=False)


def database_url() -> str:
    """Return DATABASE_URL, or SQLite at data/devices.db when it is unset or empty."""
    value = os.environ.get("DATABASE_URL", "").strip()
    return value or f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"


def openfda_api_key() -> str | None:
    """Return the openFDA API key, or None. Only pipeline commands that call openFDA need it."""
    value = os.environ.get("OPENFDA_API_KEY", "").strip()
    return value or None
