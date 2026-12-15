"""Run the real app on a free local port, backed by a SQLite file holding the SYNTHETIC
test dataset (tests/synthetic.py) plus one record whose names contain markup."""

import socket
import threading
import time

import pytest
import sqlalchemy as sa
import uvicorn

from device_map import api, db
from tests.synthetic import load_synthetic

# SYNTHETIC: a not-labelled AAA record whose brand and company are HTML, to prove the page
# shows untrusted names as text.
MARKUP_BRAND = "<img src=x onerror=alert(1)>"
MARKUP_COMPANY = "SYNTH <b>Q</b>"


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture(scope="session")
def base_url(tmp_path_factory):
    folder = tmp_path_factory.mktemp("e2e")
    engine = db.make_engine(f"sqlite:///{(folder / 'e2e.db').as_posix()}")
    load_synthetic(engine, folder)
    with engine.begin() as conn:
        conn.execute(
            db.device.insert().values(
                di="0000000000099",
                brand_name=MARKUP_BRAND,
                company_name=MARKUP_COMPANY,
                version_or_model_number=None,
                is_single_use=False,
                is_sterile=None,
                is_sterilization_prior_use=None,
                is_kit=False,
                in_distribution=True,
                publish_date=None,
            )
        )
        conn.execute(db.device_product_code.insert().values(di="0000000000099", code="AAA"))
        assert conn.execute(sa.select(sa.func.count()).select_from(db.device)).scalar_one() == 8

    port = free_port()
    server = uvicorn.Server(
        uvicorn.Config(api.create_app(engine), host="127.0.0.1", port=port, log_level="warning")
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started:
        if time.monotonic() > deadline:
            raise RuntimeError("The test server did not start within 10 seconds.")
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=5)
    engine.dispose()


@pytest.fixture
def problems(page):
    """Console errors, uncaught exceptions and dialogs seen while a test runs."""
    seen = []
    page.on(
        "console",
        lambda m: (
            seen.append(f"console {m.type}: {m.text}") if m.type in ("error", "warning") else None
        ),
    )
    page.on("pageerror", lambda e: seen.append(f"exception: {e}"))
    page.on("dialog", lambda d: (seen.append(f"dialog: {d.message}"), d.dismiss()))
    return seen
