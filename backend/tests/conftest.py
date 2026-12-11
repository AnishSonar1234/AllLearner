"""Pytest configuration.

Environment variables are set before importing the app so the cached settings
point at an isolated SQLite database and a test-only JWT secret.
"""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

BACKEND_DIR = Path(__file__).resolve().parents[1]
TEST_DB = BACKEND_DIR / "test_app.db"

if TEST_DB.exists():
    TEST_DB.unlink()

os.environ.update(
    {
        "ENVIRONMENT": "test",
        "DEBUG": "false",
        "LOG_LEVEL": "WARNING",
        "DATABASE_URL": f"sqlite+aiosqlite:///{TEST_DB.as_posix()}",
        "AUTO_CREATE_TABLES": "true",
        "SUPABASE_URL": "https://test.supabase.co",
        "SUPABASE_JWT_SECRET": "test-secret-that-is-long-enough-for-hs256",
        "SUPABASE_JWT_AUDIENCE": "authenticated",
        "MAX_RESUME_SIZE_MB": "1",
        "GROQ_API_KEY": "",
        "CORS_ORIGINS": "http://localhost:5173",
    }
)

import jwt  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

TEST_SECRET = os.environ["SUPABASE_JWT_SECRET"]
TEST_ISSUER = "https://test.supabase.co/auth/v1"


@pytest.fixture(scope="session")
def client() -> TestClient:
    with TestClient(app) as test_client:
        yield test_client
    if TEST_DB.exists():
        TEST_DB.unlink(missing_ok=True)


def make_token(
    *,
    user_id: str | None = None,
    email: str | None = None,
    full_name: str = "Test User",
    expires_delta: timedelta = timedelta(hours=1),
) -> str:
    subject = user_id or str(uuid4())
    now = datetime.now(UTC)
    payload = {
        "sub": subject,
        "email": email or f"user-{subject[:8]}@example.com",
        "role": "authenticated",
        "aud": "authenticated",
        "iss": TEST_ISSUER,
        "iat": now,
        "exp": now + expires_delta,
        "user_metadata": {"full_name": full_name},
    }
    return jwt.encode(payload, TEST_SECRET, algorithm="HS256")


def auth_headers(token: str | None = None, **kwargs) -> dict[str, str]:
    return {"Authorization": f"Bearer {token or make_token(**kwargs)}"}


@pytest.fixture
def headers() -> dict[str, str]:
    return auth_headers()


@pytest.fixture
def token_factory():
    return make_token
