"""Job recommendation endpoints."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, OptionalDbSession
from app.core.config import get_settings
from app.db.models import Profile
from app.schemas.job import JobRecommendationResponse
from app.services.job_service import fetch_live_jobs, recommend_jobs

router = APIRouter(prefix="/jobs", tags=["jobs"])


def _parse_skills(value: str | None) -> list[str] | None:
    if value is None:
        return None
    return [item.strip() for item in value.split(",") if item.strip()]


@router.get(
    "/recommendations",
    response_model=JobRecommendationResponse,
    summary="Personalised job recommendations",
)
async def recommendations(
    user: CurrentUser,
    session: OptionalDbSession,
    search: str | None = Query(default=None, max_length=120),
    level: str | None = Query(default=None, pattern="^(entry|mid|senior)$"),
    remote: bool = Query(default=False),
    skills: str | None = Query(default=None, max_length=2000),
    limit: int = Query(default=20, ge=1, le=50),
    source: Literal["curated", "live"] = Query(default="curated"),
) -> JobRecommendationResponse:
    requested_skills = _parse_skills(skills)
    if requested_skills is None and session is not None:
        profile = await session.get(Profile, user.id)
        requested_skills = list(profile.skills or []) if profile else []

    active_source: Literal["curated", "live"] = "curated"
    catalog = None
    if source == "live":
        live_catalog = await fetch_live_jobs(get_settings())
        if live_catalog:
            catalog = live_catalog
            active_source = "live"

    result = recommend_jobs(
        requested_skills or [],
        search=search,
        level=level,
        remote_only=remote,
        limit=limit,
        catalog=catalog,
        source=active_source,
    )
    return JobRecommendationResponse(
        jobs=result["jobs"],
        total=result["total"],
        profile_skills=result["profile_skills"],
        generated_at=datetime.now(UTC),
        disclaimer=result["disclaimer"],
        source=active_source,
    )
