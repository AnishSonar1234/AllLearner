"""Skill catalogue and gap analysis endpoints."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import CurrentUser, OptionalDbSession
from app.db.models import Profile
from app.schemas.skill import RoleListResponse, SkillGapResponse
from app.services.skill_service import (
    RoleNotFoundError,
    build_skill_gap,
    list_roles,
)

router = APIRouter(prefix="/skills", tags=["skills"])


def _parse_skills(value: str | None) -> list[str] | None:
    if value is None:
        return None
    return [item.strip() for item in value.split(",") if item.strip()]


@router.get("/roles", response_model=RoleListResponse, summary="Supported career roles")
async def roles(user: CurrentUser) -> RoleListResponse:
    items = list_roles()
    return RoleListResponse(roles=items, total=len(items))


@router.get("/gap", response_model=SkillGapResponse, summary="Analyze a skill gap")
async def gap(
    user: CurrentUser,
    session: OptionalDbSession,
    role: str = Query(min_length=1, max_length=120),
    skills: str | None = Query(default=None, max_length=2000),
) -> SkillGapResponse:
    requested = _parse_skills(skills)
    if requested is None and session is not None:
        profile = await session.get(Profile, user.id)
        requested = list(profile.skills or []) if profile else []

    try:
        result = build_skill_gap(role, requested or [])
    except RoleNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return SkillGapResponse.model_validate(result)
