"""Profile persistence helpers."""

from __future__ import annotations

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import AuthenticatedUser
from app.db.models import Profile


async def get_or_create_profile(session: AsyncSession, user: AuthenticatedUser) -> Profile:
    """Fetch the caller's profile, creating a safe default row when missing.

    Supabase Auth lives in a separate database, so there is no signup trigger to
    create this row. Every persistence endpoint calls this helper before writing.
    """
    profile = await session.get(Profile, user.id)
    if profile is not None:
        if user.email and profile.email != user.email:
            profile.email = user.email
        return profile

    profile = Profile(
        id=user.id,
        email=user.email,
        full_name=user.full_name or "",
        skills=[],
    )
    session.add(profile)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        existing = await session.get(Profile, user.id)
        if existing is None:
            raise
        return existing
    await session.refresh(profile)
    return profile
