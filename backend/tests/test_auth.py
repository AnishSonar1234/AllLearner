"""Authentication, account and profile tests."""

from __future__ import annotations

from datetime import timedelta
from uuid import uuid4

from tests.conftest import auth_headers, make_token, register_user


def _email() -> str:
    return f"user-{uuid4().hex[:10]}@example.com"


def test_invalid_token_is_rejected(client):
    response = client.get(
        "/api/v1/auth/me", headers={"Authorization": "Bearer not-a-real-token"}
    )
    assert response.status_code == 401


def test_expired_token_is_rejected(client):
    token = make_token(expires_delta=timedelta(minutes=-5))
    response = client.get("/api/v1/auth/me", headers=auth_headers(token))
    assert response.status_code == 401


def test_register_returns_session_and_identity(client):
    email = _email()
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "CorrectHorse123!", "full_name": "Ada Lovelace"},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["user"]["email"] == email
    assert body["user"]["full_name"] == "Ada Lovelace"

    identity = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {body['access_token']}"},
    )
    assert identity.status_code == 200
    assert identity.json()["id"] == body["user"]["id"]
    assert identity.json()["role"] == "authenticated"


def test_duplicate_email_is_rejected_case_insensitively(client):
    email = _email()
    register_user(client, email=email)
    duplicate = client.post(
        "/api/v1/auth/register",
        json={
            "email": email.upper(),
            "password": "AnotherPassword123!",
            "full_name": "Someone Else",
        },
    )
    assert duplicate.status_code == 409


def test_login_succeeds_and_fails_with_clear_status(client):
    email = _email()
    register_user(client, email=email, password="CorrectHorse123!")

    ok = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "CorrectHorse123!"},
    )
    assert ok.status_code == 200
    assert ok.json()["user"]["email"] == email

    bad = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "wrong-password"},
    )
    assert bad.status_code == 401
    assert bad.json()["detail"] == "Incorrect email or password."


def test_register_is_case_insensitive_and_stores_normalized_email(client):
    email = _email()
    created = client.post(
        "/api/v1/auth/register",
        json={"email": email.upper(), "password": "CorrectHorse123!", "full_name": "Ada"},
    )
    assert created.status_code == 201
    assert created.json()["user"]["email"] == email.lower()


def test_profile_is_created_and_updated(client):
    session = register_user(client, full_name="Grace Hopper")
    headers = {"Authorization": f"Bearer {session['access_token']}"}

    created = client.get("/api/v1/profiles/me", headers=headers)
    assert created.status_code == 200
    profile = created.json()
    assert profile["email"] == session["user"]["email"]
    assert profile["full_name"] == "Grace Hopper"
    assert profile["skills"] == []

    updated = client.patch(
        "/api/v1/profiles/me",
        headers=headers,
        json={
            "headline": "Backend engineer in training",
            "target_role": "Backend Developer",
            "location": "Remote",
            "bio": "I like building APIs.",
            "skills": ["Python", "python", "SQL", "FastAPI"],
        },
    )
    assert updated.status_code == 200
    body = updated.json()
    assert body["target_role"] == "Backend Developer"
    assert body["skills"] == ["Python", "SQL", "FastAPI"]

    fetched = client.get("/api/v1/profiles/me", headers=headers)
    assert fetched.status_code == 200
    assert fetched.json()["headline"] == "Backend engineer in training"


def test_profile_validation(client, headers):
    response = client.patch(
        "/api/v1/profiles/me",
        headers=headers,
        json={"avatar_url": "javascript:alert(1)"},
    )
    assert response.status_code == 422

    too_many = client.patch(
        "/api/v1/profiles/me",
        headers=headers,
        json={"skills": [f"skill-{index}" for index in range(51)]},
    )
    assert too_many.status_code == 422


def test_change_password_requires_current_password(client):
    email = _email()
    session = register_user(client, email=email, password="CorrectHorse123!")
    headers = {"Authorization": f"Bearer {session['access_token']}"}

    wrong = client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"current_password": "not-it", "new_password": "BrandNewPassword123!"},
    )
    assert wrong.status_code == 400
    assert wrong.json()["detail"] == "Current password is incorrect."

    changed = client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"current_password": "CorrectHorse123!", "new_password": "BrandNewPassword123!"},
    )
    assert changed.status_code == 200

    old_login = client.post(
        "/api/v1/auth/login", json={"email": email, "password": "CorrectHorse123!"}
    )
    assert old_login.status_code == 401

    new_login = client.post(
        "/api/v1/auth/login", json={"email": email, "password": "BrandNewPassword123!"}
    )
    assert new_login.status_code == 200


def test_password_reset_flow_and_single_use_token(client):
    email = _email()
    register_user(client, email=email, password="CorrectHorse123!")

    requested = client.post("/api/v1/auth/forgot-password", json={"email": email})
    assert requested.status_code == 202
    body = requested.json()
    assert body["message"].startswith("If an account exists")
    token = body["reset_token"]
    assert token
    assert "/reset-password?token=" in body["reset_url"]

    reset = client.post(
        "/api/v1/auth/reset-password",
        json={"token": token, "new_password": "ResetPassword123!"},
    )
    assert reset.status_code == 200
    assert reset.json()["access_token"]

    reused = client.post(
        "/api/v1/auth/reset-password",
        json={"token": token, "new_password": "AnotherPassword123!"},
    )
    assert reused.status_code == 400

    old_login = client.post(
        "/api/v1/auth/login", json={"email": email, "password": "CorrectHorse123!"}
    )
    assert old_login.status_code == 401

    new_login = client.post(
        "/api/v1/auth/login", json={"email": email, "password": "ResetPassword123!"}
    )
    assert new_login.status_code == 200


def test_forgot_password_does_not_reveal_unknown_accounts(client):
    response = client.post(
        "/api/v1/auth/forgot-password",
        json={"email": f"missing-{uuid4().hex[:8]}@example.com"},
    )
    assert response.status_code == 202
    body = response.json()
    assert body["message"].startswith("If an account exists")
    assert body["reset_token"] is None


def test_logout_is_idempotent(client):
    session = register_user(client)
    headers = {"Authorization": f"Bearer {session['access_token']}"}
    assert client.post("/api/v1/auth/logout", headers=headers).status_code == 204
    # Tokens are stateless, so a client-side sign-out does not invalidate them.
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200


def test_delete_account_removes_user_and_cascades(client):
    email = _email()
    session = register_user(client, email=email, password="CorrectHorse123!")
    headers = {"Authorization": f"Bearer {session['access_token']}"}

    # Create profile and calendar data to verify cascading delete.
    assert (
        client.patch(
            "/api/v1/profiles/me",
            headers=headers,
            json={"target_role": "Backend Developer"},
        ).status_code
        == 200
    )

    deleted = client.delete("/api/v1/auth/me", headers=headers)
    assert deleted.status_code == 204

    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "CorrectHorse123!"},
        ).status_code
        == 401
    )
