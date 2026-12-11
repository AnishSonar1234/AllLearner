"""Profile endpoints."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.schemas.profile import ProfileOut, ProfileUpdate
from app.services.profile_service import get_or_create_profile

router = APIRouter(prefix="/profiles", tags=["profiles"])


@router.get("/me", response_model=ProfileOut, summary="Get the current user's profile")
async def read_profile(user: CurrentUser, session: DbSession) -> ProfileOut:
    profile = await get_or_create_profile(session, user)
    await session.commit()
    await session.refresh(profile)
    return ProfileOut.model_validate(profile)


@router.patch("/me", response_model=ProfileOut, summary="Update the current user's profile")
async def update_profile(
    payload: ProfileUpdate, user: CurrentUser, session: DbSession
) -> ProfileOut:
    profile = await get_or_create_profile(session, user)
    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(profile, field, value)
    await session.commit()
    await session.refresh(profile)
    return ProfileOut.model_validate(profile)
