"""Database fixtures: SQLite always, PostgreSQL as well when TEST_POSTGRES_URL is set."""

import os

import pytest

from device_map import db

BACKENDS = ["sqlite"] + (["postgresql"] if os.environ.get("TEST_POSTGRES_URL") else [])


@pytest.fixture(params=BACKENDS)
def engine(request, tmp_path):
    if request.param == "sqlite":
        url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"
    else:
        url = os.environ["TEST_POSTGRES_URL"]
    engine = db.make_engine(url)
    yield engine
    engine.dispose()
