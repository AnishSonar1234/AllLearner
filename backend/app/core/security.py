"""JWT verification for Supabase Auth access tokens."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient
from jwt.exceptions import InvalidTokenError

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)

bearer_scheme = HTTPBearer(auto_error=False)

# Supabase currently signs tokens with HS256 (legacy) or asymmetric keys.
_ASYMMETRIC_ALGORITHMS = {"RS256", "RS384", "RS512", "ES256", "ES384", "ES512", "EdDSA"}
_SYMMETRIC_ALGORITHMS = {"HS256", "HS384", "HS512"}


@dataclass(frozen=True)
class AuthenticatedUser:
    """The verified identity attached to a request by Supabase Auth."""

    id: UUID
    email: str
    role: str = "authenticated"
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def full_name(self) -> str | None:
        value = self.metadata.get("full_name") or self.metadata.get("name")
        return str(value) if value else None


@lru_cache
def _jwks_client(url: str) -> PyJWKClient:
    return PyJWKClient(url, cache_keys=True, lifespan=300)


def _decode_token(token: str, settings: Settings, algorithm: str) -> dict[str, Any]:
    options = {
        "require": ["exp", "sub", "aud"],
        "verify_aud": True,
        "verify_exp": True,
        "verify_iat": False,
    }
    kwargs: dict[str, Any] = {
        "algorithms": [algorithm],
        "audience": settings.supabase_jwt_audience,
        "options": options,
    }
    issuer = settings.jwt_issuer
    if issuer:
        kwargs["issuer"] = issuer

    if settings.supabase_jwt_secret:
        if algorithm not in _SYMMETRIC_ALGORITHMS:
            raise InvalidTokenError("Unexpected signing algorithm")
        return jwt.decode(token, settings.supabase_jwt_secret, **kwargs)

    jwks_url = settings.jwks_url
    if not jwks_url:
        raise InvalidTokenError("JWT verification is not configured")

    signing_key = _jwks_client(jwks_url).get_signing_key_from_jwt(token)
    return jwt.decode(token, signing_key.key, **kwargs)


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

    token = credentials.credentials
    try:
        header = jwt.get_unverified_header(token)
        algorithm = str(header.get("alg", ""))
        if algorithm not in _ASYMMETRIC_ALGORITHMS | _SYMMETRIC_ALGORITHMS:
            raise InvalidTokenError("Unsupported signing algorithm")

        payload = await asyncio.to_thread(_decode_token, token, settings, algorithm)
    except InvalidTokenError as exc:
        logger.info("Rejected invalid access token: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except Exception as exc:  # noqa: BLE001 - network/JWKS errors must not leak
        logger.exception("Unable to verify access token")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not verify access token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    subject = payload.get("sub")
    try:
        user_id = UUID(str(subject))
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token subject is not a valid user id",
        ) from exc

    metadata = payload.get("user_metadata")
    if not isinstance(metadata, dict):
        metadata = {}

    return AuthenticatedUser(
        id=user_id,
        email=str(payload.get("email") or ""),
        role=str(payload.get("role") or "authenticated"),
        metadata=metadata,
    )


CurrentUser = Depends(get_current_user)
