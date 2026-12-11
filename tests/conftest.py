import os
from pathlib import Path

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://postgres:postgres@localhost:5432/room_booking_test",
)
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["RATE_LIMIT_ENABLED"] = "false"
os.environ.setdefault("JWT_SECRET", "test-only-secret-that-is-long-enough-123")

from collections.abc import Callable, Iterator

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text, update
from sqlalchemy.engine import make_url

from alembic import command
from app.db.session import SessionLocal, engine
from app.main import app
from app.models import User
from tests.utils import PASSWORD


@pytest.fixture(scope="session", autouse=True)
def _database() -> None:
    url = make_url(TEST_DATABASE_URL)
    admin_engine = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin_engine.connect() as conn:
        exists = conn.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": url.database}
        )
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{url.database}"'))
    admin_engine.dispose()

    command.upgrade(Config(str(Path(__file__).parent.parent / "alembic.ini")), "head")


@pytest.fixture(autouse=True)
def _clean_tables() -> Iterator[None]:
    yield
    with engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE bookings, rooms, refresh_tokens, rate_limits, users RESTART IDENTITY CASCADE"
            )
        )


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def make_user(client: TestClient) -> Callable[..., dict]:
    def _make(email: str = "user@example.com", role: str = "user") -> dict:
        resp = client.post("/api/v1/auth/register", json={"email": email, "password": PASSWORD})
        assert resp.status_code == 201, resp.text
        user_id = resp.json()["id"]
        if role != "user":
            with SessionLocal() as db:
                db.execute(update(User).where(User.id == user_id).values(role=role))
                db.commit()
        login = client.post("/api/v1/auth/login", data={"username": email, "password": PASSWORD})
        token = login.json()["access_token"]
        return {"id": user_id, "email": email, "headers": {"Authorization": f"Bearer {token}"}}

    return _make


@pytest.fixture
def user(make_user) -> dict:
    return make_user("user@example.com")


@pytest.fixture
def other_user(make_user) -> dict:
    return make_user("other@example.com")


@pytest.fixture
def admin(make_user) -> dict:
    return make_user("admin@example.com", role="admin")


@pytest.fixture
def room(client: TestClient, admin: dict) -> dict:
    resp = client.post(
        "/api/v1/rooms",
        json={"name": "Alpha", "capacity": 6, "equipment": ["projector", "whiteboard"]},
        headers=admin["headers"],
    )
    assert resp.status_code == 201, resp.text
    return resp.json()
