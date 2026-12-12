"""Account, credential and password-reset persistence."""

from __future__ import annotations

import asyncio
import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password, verify_password, verify_password_or_dummy
from app.db.models import PasswordResetToken, Profile, User


class EmailAlreadyRegisteredError(Exception):
    """Raised when a normalized email already has an account."""


class InvalidCredentialsError(Exception):
    """Raised when an email/password pair does not match an active account."""


class InvalidPasswordResetTokenError(Exception):
    """Raised when a reset token is unknown, used or expired."""


class IncorrectCurrentPasswordError(Exception):
    """Raised when the supplied current password is wrong."""


def normalize_email(email: str) -> str:
    return email.strip().lower()


async def find_user_by_email(session: AsyncSession, email: str) -> User | None:
    result = await session.execute(select(User).where(User.email == normalize_email(email)))
    return result.scalar_one_or_none()


async def _find_user_by_id(session: AsyncSession, user_id: UUID) -> User | None:
    return await session.get(User, user_id)


async def register_user(
    session: AsyncSession, *, email: str, password: str, full_name: str
) -> User:
    """Create the account and its matching profile in one transaction."""
    normalized = normalize_email(email)
    existing = await find_user_by_email(session, normalized)
    if existing is not None:
        raise EmailAlreadyRegisteredError

    password_hash = await asyncio.to_thread(hash_password, password)
    user = User(
        email=normalized,
        password_hash=password_hash,
        full_name=full_name.strip(),
        is_active=True,
    )
    session.add(user)
    await session.flush()

    session.add(
        Profile(
            id=user.id,
            email=normalized,
            full_name=user.full_name,
            skills=[],
        )
    )
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise EmailAlreadyRegisteredError from exc
    await session.refresh(user)
    return user


async def authenticate_user(
    session: AsyncSession, *, email: str, password: str
) -> User | None:
    """Return the account for valid credentials, otherwise ``None``."""
    user = await find_user_by_email(session, email)
    is_valid = await asyncio.to_thread(
        verify_password_or_dummy,
        password,
        user.password_hash if user else None,
    )
    if user is None or not is_valid or not user.is_active:
        return None

    user.last_sign_in_at = datetime.now(UTC)
    await session.commit()
    await session.refresh(user)
    return user


def _hash_reset_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_password_reset_token(expires_minutes: int) -> tuple[str, datetime]:
    """Build a single-use reset token and its expiry."""
    token = secrets.token_urlsafe(32)
    expires_at = datetime.now(UTC) + timedelta(minutes=expires_minutes)
    return token, expires_at


async def store_password_reset_token(
    session: AsyncSession, user: User, token: str, expires_at: datetime
) -> None:
    """Replace any outstanding reset tokens for the account."""
    await session.execute(
        delete(PasswordResetToken).where(PasswordResetToken.user_id == user.id)
    )
    session.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=_hash_reset_token(token),
            expires_at=expires_at,
        )
    )
    await session.commit()


def _is_expired(expires_at: datetime) -> bool:
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    return expires_at <= datetime.now(UTC)


async def reset_password(session: AsyncSession, *, token: str, new_password: str) -> User:
    """Consume a reset token and replace the account password."""
    result = await session.execute(
        select(PasswordResetToken).where(
            PasswordResetToken.token_hash == _hash_reset_token(token),
            PasswordResetToken.used_at.is_(None),
        )
    )
    reset = result.scalar_one_or_none()
    if reset is None or _is_expired(reset.expires_at):
        raise InvalidPasswordResetTokenError

    user = await _find_user_by_id(session, reset.user_id)
    if user is None or not user.is_active:
        raise InvalidPasswordResetTokenError

    user.password_hash = await asyncio.to_thread(hash_password, new_password)
    reset.used_at = datetime.now(UTC)
    await session.commit()
    await session.refresh(user)
    return user


async def change_password(
    session: AsyncSession, *, user_id: UUID, current_password: str, new_password: str
) -> User:
    """Change the password for an authenticated account."""
    user = await _find_user_by_id(session, user_id)
    if user is None or not user.is_active:
        raise InvalidCredentialsError

    is_valid = await asyncio.to_thread(
        verify_password, current_password, user.password_hash
    )
    if not is_valid:
        raise IncorrectCurrentPasswordError

    user.password_hash = await asyncio.to_thread(hash_password, new_password)
    await session.commit()
    await session.refresh(user)
    return user
