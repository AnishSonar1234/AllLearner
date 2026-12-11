"""Authentication and profile tests."""

from __future__ import annotations

from datetime import timedelta

from tests.conftest import auth_headers, make_token


def test_invalid_token_is_rejected(client):
    response = client.get(
        "/api/v1/auth/me", headers={"Authorization": "Bearer not-a-real-token"}
    )
    assert response.status_code == 401


def test_expired_token_is_rejected(client):
    token = make_token(expires_delta=timedelta(minutes=-5))
    response = client.get("/api/v1/auth/me", headers=auth_headers(token))
    assert response.status_code == 401


def test_valid_token_returns_identity(client):
    token = make_token(email="ada@example.com", full_name="Ada Lovelace")
    response = client.get("/api/v1/auth/me", headers=auth_headers(token))
    assert response.status_code == 200
    body = response.json()
    assert body["email"] == "ada@example.com"
    assert body["full_name"] == "Ada Lovelace"
    assert body["role"] == "authenticated"


def test_profile_is_created_and_updated(client):
    token = make_token(email="grace@example.com", full_name="Grace Hopper")
    headers = auth_headers(token)

    created = client.get("/api/v1/profiles/me", headers=headers)
    assert created.status_code == 200
    profile = created.json()
    assert profile["email"] == "grace@example.com"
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
