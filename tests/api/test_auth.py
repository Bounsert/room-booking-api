from datetime import UTC, datetime, timedelta

import jwt

from app.core.config import settings
from tests.utils import PASSWORD


def test_register_returns_user_without_password_fields(client):
    resp = client.post(
        "/api/v1/auth/register", json={"email": "New@Example.com", "password": PASSWORD}
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["email"] == "new@example.com"
    assert body["role"] == "user"
    assert "password" not in body and "hashed_password" not in body


def test_register_cannot_choose_role(client):
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": "evil@example.com", "password": PASSWORD, "role": "admin"},
    )
    assert resp.status_code == 201
    assert resp.json()["role"] == "user"


def test_register_duplicate_email_is_conflict(client, user):
    resp = client.post("/api/v1/auth/register", json={"email": user["email"], "password": PASSWORD})
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "conflict"


def test_register_short_password_is_validation_error(client):
    resp = client.post("/api/v1/auth/register", json={"email": "a@example.com", "password": "123"})
    assert resp.status_code == 422
    error = resp.json()["error"]
    assert error["code"] == "validation_error"
    assert error["details"][0]["field"] == "body.password"


def test_login_success_and_me(client, user):
    resp = client.get("/api/v1/auth/me", headers=user["headers"])
    assert resp.status_code == 200
    assert resp.json()["email"] == user["email"]


def test_login_wrong_password_and_unknown_user_look_identical(client, user):
    wrong = client.post("/api/v1/auth/login", data={"username": user["email"], "password": "nope"})
    unknown = client.post(
        "/api/v1/auth/login", data={"username": "ghost@example.com", "password": "nope"}
    )
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_me_without_token_is_unauthorized_in_standard_format(client):
    resp = client.get("/api/v1/auth/me")
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "unauthorized"


def test_garbage_and_expired_tokens_are_rejected(client, user):
    garbage = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer abc.def.ghi"})
    assert garbage.status_code == 401

    expired = jwt.encode(
        {"sub": str(user["id"]), "exp": datetime.now(UTC) - timedelta(minutes=1)},
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired}"})
    assert resp.status_code == 401


def test_token_signed_with_other_secret_is_rejected(client, user):
    forged = jwt.encode(
        {"sub": str(user["id"]), "exp": datetime.now(UTC) + timedelta(minutes=5)},
        "x" * 40,
        algorithm="HS256",
    )
    resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {forged}"})
    assert resp.status_code == 401
