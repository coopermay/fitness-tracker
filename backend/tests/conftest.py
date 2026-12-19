"""Test fixtures.

Tests run against a separate `lifts_test` database in the same Postgres
container, so your real data is never touched. Postgres must be running
(`docker compose up -d db`).

The schema is built by running the real Alembic migrations (down, then up),
so the migrations are tested too. Each test starts with empty tables plus the
owner (user 1, blank username and password, with default settings and a gym).
`client` is logged in as the owner; `mom_client` as a second user.
"""

import os
import re
from email.message import EmailMessage
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, make_url, text
from sqlmodel import Session

from app import approvals
from app.db import get_session
from app.main import app
from app.users import create_user

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://lifts:lifts@localhost:5432/lifts_test",
)
BACKEND_DIR = Path(__file__).resolve().parents[1]


def create_test_database_if_missing() -> None:
    url = make_url(TEST_DATABASE_URL)
    # CREATE DATABASE can't run inside a transaction, hence AUTOCOMMIT.
    admin_engine = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin_engine.connect() as connection:
        exists = connection.execute(
            text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": url.database}
        ).scalar()
        if not exists:
            connection.execute(text(f'CREATE DATABASE "{url.database}"'))
    admin_engine.dispose()


@pytest.fixture(scope="session")
def engine():
    create_test_database_if_missing()
    alembic_config = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_config.set_main_option("sqlalchemy.url", TEST_DATABASE_URL)
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")

    engine = create_engine(TEST_DATABASE_URL)
    yield engine
    engine.dispose()


@pytest.fixture
def session(engine):
    with engine.begin() as connection:
        connection.execute(
            text(
                "TRUNCATE login_sessions, split_days, sets, lifts, machines, muscle_groups, "
                "gyms, settings, users RESTART IDENTITY CASCADE"
            )
        )
    with Session(engine) as session:
        create_user(session, "", "")  # the owner, user 1
        session.commit()
        yield session


@pytest.fixture(autouse=True)
def outbox(monkeypatch) -> list[EmailMessage]:
    """Approval emails are collected here instead of being sent."""
    sent: list[EmailMessage] = []
    monkeypatch.setattr(approvals, "send_email", sent.append)
    return sent


def approval_token(message: EmailMessage) -> str:
    """The token from the link in an approval email."""
    return re.search(r"/approve/(\S+)", message.get_content()).group(1)


def logged_in_client(username: str, password: str, outbox: list[EmailMessage]) -> TestClient:
    """Logs in, then approves the login with the link from the email it sent."""
    # https, because the session cookie is Secure and isn't sent over plain http.
    test_client = TestClient(app, base_url="https://testserver")
    response = test_client.post("/api/auth/login", json={"username": username, "password": password})
    assert response.status_code == 202, response.text
    approval = test_client.post(f"/api/auth/approvals/{approval_token(outbox[-1])}", json={"approve": True})
    assert approval.status_code == 200, approval.text
    return test_client


@pytest.fixture
def anonymous_client(session):
    """An API client that isn't logged in."""
    app.dependency_overrides[get_session] = lambda: session
    yield TestClient(app, base_url="https://testserver")
    app.dependency_overrides.clear()


@pytest.fixture
def client(anonymous_client, outbox):
    """An API client logged in as the owner, using the test database."""
    return logged_in_client("", "", outbox)


@pytest.fixture
def mom_client(session, anonymous_client, outbox):
    """A second user, logged in."""
    create_user(session, "mom", "mom")
    session.commit()
    return logged_in_client("mom", "mom", outbox)


@pytest.fixture
def gym_id(client) -> int:
    return client.post("/api/gyms", json={"name": "Main gym"}).json()["id"]


@pytest.fixture
def muscle_group_id(client) -> int:
    return client.post("/api/muscle-groups", json={"name": "Chest"}).json()["id"]


@pytest.fixture
def lift_id(client, muscle_group_id) -> int:
    response = client.post("/api/lifts", json={"name": "Bench", "muscle_group_id": muscle_group_id})
    return response.json()["id"]
