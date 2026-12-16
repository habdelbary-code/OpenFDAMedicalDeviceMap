"""Engine creation, including the read-only SQLite address used in the public image."""

import pytest
import sqlalchemy as sa
from sqlalchemy.exc import OperationalError

from device_map import db


def test_plain_sqlite_path_creates_its_folder(tmp_path):
    target = tmp_path / "new" / "test.db"
    engine = db.make_engine(f"sqlite:///{target.as_posix()}")
    with engine.connect() as conn:
        conn.execute(sa.text("SELECT 1"))
    engine.dispose()
    assert target.exists()


def read_only(path):
    return db.make_engine(f"sqlite:///file:{path.as_posix()}?mode=ro&immutable=1&uri=true")


def test_read_only_uri_reads_and_creates_no_folder(tmp_path, monkeypatch):
    path = tmp_path / "data.db"
    writable = db.make_engine(f"sqlite:///{path.as_posix()}")
    with writable.begin() as conn:
        conn.execute(sa.text("CREATE TABLE t (x INTEGER)"))
        conn.execute(sa.text("INSERT INTO t VALUES (1)"))
    writable.dispose()

    monkeypatch.chdir(tmp_path)
    before = sorted(p.name for p in tmp_path.iterdir())
    engine = read_only(path)
    with engine.connect() as conn:
        assert conn.execute(sa.text("SELECT x FROM t")).scalar_one() == 1
    assert sorted(p.name for p in tmp_path.iterdir()) == before  # no "file:" folder

    with pytest.raises(OperationalError), engine.begin() as conn:
        conn.execute(sa.text("INSERT INTO t VALUES (2)"))
    engine.dispose()
