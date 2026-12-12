"""Password hashing and JWT utilities for first-party authentication."""

from __future__ import annotations

import logging
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Any
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)

bearer_scheme = HTTPBearer(auto_error=False)

_password_hasher = PasswordHash.recommended()

TOKEN_TYPE = "bearer"


@dataclass(frozen=True)
class AuthenticatedUser:
    """The identity attached to an authenticated request."""

    id: UUID
    email: str
    role: str = "authenticated"
    full_name: str | None = None


def hash_password(password: str) -> str:
    """Return a salted Argon2 hash suitable for storage."""
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Check a plaintext password against a stored hash."""
    try:
        return _password_hasher.verify(password, password_hash)
    except Exception:  # noqa: BLE001 - malformed hashes must fail closed
        logger.warning("Rejected an unreadable password hash")
        return False


@lru_cache
def _dummy_password_hash() -> str:
    """A hash used to keep failed logins roughly constant-time."""
    return hash_password(secrets.token_urlsafe(24))


def verify_password_or_dummy(password: str, password_hash: str | None) -> bool:
    """Verify a password, hashing against a dummy value for unknown accounts."""
    if password_hash:
        return verify_password(password, password_hash)
    verify_password(password, _dummy_password_hash())
    return False


def create_access_token(
    *,
    user_id: UUID,
    email: str,
    full_name: str | None,
    settings: Settings | None = None,
) -> str:
    """Issue a signed bearer token for the given account."""
    settings = settings or get_settings()
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "email": email,
        "name": full_name or "",
        "role": "authenticated",
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_expire_minutes),
        "jti": secrets.token_urlsafe(16),
    }
    return jwt.encode(payload, settings.jwt_signing_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str, settings: Settings) -> dict[str, Any]:
    """Decode and validate a bearer token, raising ``InvalidTokenError``."""
    return jwt.decode(
        token,
        settings.jwt_signing_key,
        algorithms=[settings.jwt_algorithm],
        audience=settings.jwt_audience,
        issuer=settings.jwt_issuer,
        options={
            "require": ["exp", "iat", "sub", "aud", "iss"],
            "verify_exp": True,
            "verify_iat": True,
            "verify_aud": True,
            "verify_iss": True,
        },
    )


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
) -> AuthenticatedUser:
    """Resolve and verify the bearer token, returning the auth identity."""

    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not settings.auth_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is not configured on the server",
        )

    try:
        payload = decode_access_token(credentials.credentials, settings)
    except InvalidTokenError as exc:
        logger.info("Rejected invalid access token: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except Exception as exc:  # noqa: BLE001 - never leak verification details
        logger.exception("Unable to verify access token")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not verify access token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    try:
        user_id = UUID(str(payload.get("sub")))
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token subject is not a valid user id",
        ) from exc

    full_name = payload.get("name")
    return AuthenticatedUser(
        id=user_id,
        email=str(payload.get("email") or ""),
        role=str(payload.get("role") or "authenticated"),
        full_name=str(full_name) if isinstance(full_name, str) and full_name else None,
    )
