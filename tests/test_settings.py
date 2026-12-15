from device_map import settings

DEFAULT_URL = f"sqlite:///{settings.DEFAULT_DB_PATH.as_posix()}"


def test_database_url_defaults_to_sqlite_in_data_dir(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert settings.database_url() == DEFAULT_URL
    assert settings.DEFAULT_DB_PATH == settings.PROJECT_ROOT / "data" / "devices.db"


def test_empty_database_url_uses_default(monkeypatch):
    # The settings template ships with DATABASE_URL left empty.
    monkeypatch.setenv("DATABASE_URL", "")
    assert settings.database_url() == DEFAULT_URL


def test_database_url_override(monkeypatch):
    url = "postgresql+psycopg://user:placeholder@127.0.0.1:5432/devices"
    monkeypatch.setenv("DATABASE_URL", url)
    assert settings.database_url() == url


def test_api_key_is_optional(monkeypatch):
    monkeypatch.delenv("OPENFDA_API_KEY", raising=False)
    assert settings.openfda_api_key() is None
