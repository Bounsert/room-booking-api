from datetime import UTC, datetime, timedelta

from sqlalchemy import update

from app.db.session import SessionLocal
from app.models import RefreshToken
from tests.utils import PASSWORD


def _login(client, email: str) -> dict:
    resp = client.post("/api/v1/auth/login", data={"username": email, "password": PASSWORD})
    assert resp.status_code == 200
    return resp.json()


def _refresh(client, token: str):
    return client.post("/api/v1/auth/refresh", json={"refresh_token": token})


def test_login_returns_access_and_refresh_tokens(client, user):
    tokens = _login(client, user["email"])
    assert tokens["access_token"] and tokens["refresh_token"]
    assert tokens["token_type"] == "bearer"


def test_refresh_rotates_tokens_and_new_access_token_works(client, user):
    tokens = _login(client, user["email"])
    resp = _refresh(client, tokens["refresh_token"])
    assert resp.status_code == 200
    new_tokens = resp.json()
    assert new_tokens["refresh_token"] != tokens["refresh_token"]

    me = client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {new_tokens['access_token']}"}
    )
    assert me.status_code == 200


def test_reusing_a_rotated_refresh_token_revokes_the_whole_family(client, user):
    first = _login(client, user["email"])
    second = _refresh(client, first["refresh_token"]).json()

    assert _refresh(client, first["refresh_token"]).status_code == 401
    assert _refresh(client, second["refresh_token"]).status_code == 401


def test_expired_refresh_token_is_rejected(client, user):
    tokens = _login(client, user["email"])
    with SessionLocal() as db:
        db.execute(update(RefreshToken).values(expires_at=datetime.now(UTC) - timedelta(minutes=1)))
        db.commit()
    assert _refresh(client, tokens["refresh_token"]).status_code == 401


def test_unknown_refresh_token_is_rejected(client):
    resp = _refresh(client, "not-a-real-token")
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "unauthorized"


def test_logout_revokes_refresh_token(client, user):
    tokens = _login(client, user["email"])
    assert (
        client.post(
            "/api/v1/auth/logout", json={"refresh_token": tokens["refresh_token"]}
        ).status_code
        == 204
    )
    assert _refresh(client, tokens["refresh_token"]).status_code == 401


def test_logout_with_unknown_token_is_still_204(client):
    assert client.post("/api/v1/auth/logout", json={"refresh_token": "nope"}).status_code == 204


def test_refresh_requires_a_body(client):
    assert client.post("/api/v1/auth/refresh", json={}).status_code == 422
