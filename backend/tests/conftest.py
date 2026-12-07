import os

# Must run BEFORE any "app" import, so the whole app uses the test database.
os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]

from datetime import date  # noqa: E402

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402

from app.db import engine  # noqa: E402
from app.main import app  # noqa: E402

TODAY = date(2026, 12, 6)


def _create_test_database() -> None:
    url = make_url(os.environ["TEST_DATABASE_URL"])
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.scalar(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": url.database})
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{url.database}"'))
    admin.dispose()


@pytest.fixture(scope="session", autouse=True)
def database():
    _create_test_database()
    command.upgrade(Config("alembic.ini"), "head")
    yield


@pytest.fixture(autouse=True)
def clean_tables(database):
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE loan, member, game RESTART IDENTITY CASCADE"))
    yield


@pytest.fixture(autouse=True)
def frozen_today(monkeypatch):
    monkeypatch.setattr("app.services.loans.today", lambda: TODAY)
    monkeypatch.setattr("app.schemas.today", lambda: TODAY)
    return TODAY


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def seeded():
    from app.importer.__main__ import run

    run("seed/library.txt")