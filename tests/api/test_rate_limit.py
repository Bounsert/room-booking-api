from datetime import UTC, datetime, timedelta

import pytest

from app.core.config import settings
from app.services import rate_limit


@pytest.fixture
def clock(monkeypatch):
    state = {"now": datetime(2030, 1, 1, 12, 0, 5, tzinfo=UTC)}
    monkeypatch.setattr(settings, "rate_limit_enabled", True)
    monkeypatch.setattr(rate_limit, "_now", lambda: state["now"])
    return state


BAD_LOGIN = {"username": "ghost@example.com", "password": "wrong-password"}


def test_login_is_limited_after_ten_attempts(client, clock):
    for _ in range(10):
        assert client.post("/api/v1/auth/login", data=BAD_LOGIN).status_code == 401

    resp = client.post("/api/v1/auth/login", data=BAD_LOGIN)
    assert resp.status_code == 429
    assert resp.json()["error"]["code"] == "rate_limited"
    assert resp.headers["Retry-After"] == "55"


def test_limit_resets_in_the_next_window(client, clock):
    for _ in range(11):
        client.post("/api/v1/auth/login", data=BAD_LOGIN)
    clock["now"] += timedelta(seconds=60)
    assert client.post("/api/v1/auth/login", data=BAD_LOGIN).status_code == 401


def test_register_is_limited_after_five_attempts(client, clock):
    statuses = [
        client.post(
            "/api/v1/auth/register",
            json={"email": f"user{i}@example.com", "password": "long-enough-password"},
        ).status_code
        for i in range(6)
    ]
    assert statuses == [201] * 5 + [429]


def test_limits_are_tracked_per_endpoint(client, clock):
    for _ in range(11):
        client.post("/api/v1/auth/login", data=BAD_LOGIN)
    resp = client.post("/api/v1/auth/refresh", json={"refresh_token": "nope"})
    assert resp.status_code == 401
