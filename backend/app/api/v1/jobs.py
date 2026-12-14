"""Job search, provider sync, AI matching, and saved-jobs endpoints."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import CurrentUser, DbSession, OptionalDbSession
from app.core.config import get_settings
from app.db.models import Profile
from app.schemas.common import MessageResponse
from app.schemas.job import (
    JobMatch,
    JobMatchAnalyzeRequest,
    JobRecommendationResponse,
    JobSyncRequest,
    JobSyncResponse,
    SavedJobListResponse,
    SavedJobOut,
    SaveJobRequest,
)
from app.services.application_service import (
    list_saved_jobs,
    save_job_for_user,
    unsave_job_for_user,
)
from app.services.job_service import (
    fetch_live_jobs,
    get_job_detail_and_analyze,
    recommend_jobs,
    search_jobs_db,
    sync_external_jobs,
)

router = APIRouter(prefix="/jobs", tags=["jobs"])

_ALLOWED_SOURCES = {"all", "curated", "live", "arbeitnow", "adzuna", "external_feed"}


def _parse_skills(value: str | None) -> list[str] | None:
    if value is None:
        return None
    cleaned = [item.strip() for item in value.split(",") if item.strip()]
    return cleaned if cleaned else None


@router.get(
    "/recommendations",
    response_model=JobRecommendationResponse,
    summary="Search and rank personalized job recommendations",
)
@router.get(
    "",
    response_model=JobRecommendationResponse,
    summary="Search jobs with hybrid AI compatibility matching",
)
async def recommendations(
    user: CurrentUser,
    session: OptionalDbSession,
    search: str | None = Query(default=None, max_length=120),
    role: str | None = Query(default=None, max_length=120),
    company: str | None = Query(default=None, max_length=120),
    location: str | None = Query(default=None, max_length=120),
    work_mode: Literal["remote", "hybrid", "onsite"] | None = Query(default=None),
    level: Literal["entry", "mid", "senior"] | None = Query(default=None),
    remote: bool = Query(default=False),
    skills: str | None = Query(default=None, max_length=2000),
    skill_filter: str | None = Query(default=None, max_length=2000),
    source: str = Query(default="curated"),
    sort_by: Literal["match", "recent", "salary", "company"] = Query(default="match"),
    sort_order: Literal["asc", "desc"] = Query(default="desc"),
    page: int = Query(default=1, ge=1, le=500),
    page_size: int | None = Query(default=None, ge=1, le=50),
    limit: int = Query(default=20, ge=1, le=50),
    include_ai: bool = Query(default=False),
) -> JobRecommendationResponse:
    if source not in _ALLOWED_SOURCES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unsupported job source '{source}'.",
        )

    requested_skills = _parse_skills(skills)
    parsed_skill_filter = _parse_skills(skill_filter)
    effective_page_size = page_size or limit
    settings = get_settings()

    if session is not None:
        result = await search_jobs_db(
            session,
            settings,
            user_id=user.id,
            candidate_skills=requested_skills,
            search=search,
            role=role,
            company=company,
            location=location,
            work_mode=work_mode,
            remote_only=remote,
            level=level,
            skill_filters=parsed_skill_filter,
            source=source,
            sort_by=sort_by,
            sort_order=sort_order,
            page=page,
            page_size=effective_page_size,
            include_ai=include_ai,
        )
        return JobRecommendationResponse(
            jobs=result["jobs"],
            total=result["total"],
            page=result["page"],
            page_size=result["page_size"],
            total_pages=result["total_pages"],
            profile_skills=result["profile_skills"],
            generated_at=datetime.now(UTC),
            disclaimer=result["disclaimer"],
            source=result["source"],
            available_sources=result["available_sources"],
        )

    if requested_skills is None and session is not None:
        profile = await session.get(Profile, user.id)
        requested_skills = list(profile.skills or []) if profile else []

    active_source = "curated"
    catalog = None
    if source == "live":
        live_catalog = await fetch_live_jobs(settings)
        if live_catalog:
            catalog = live_catalog
            active_source = "live"

    result = recommend_jobs(
        requested_skills or [],
        search=search,
        role=role,
        company=company,
        location=location,
        work_mode=work_mode,
        level=level,
        remote_only=remote,
        skill_filters=parsed_skill_filter,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=effective_page_size,
        limit=limit,
        catalog=catalog,
        source=active_source,
    )
    return JobRecommendationResponse(
        jobs=result["jobs"],
        total=result["total"],
        page=result["page"],
        page_size=result["page_size"],
        total_pages=result["total_pages"],
        profile_skills=result["profile_skills"],
        generated_at=datetime.now(UTC),
        disclaimer=result["disclaimer"],
        source=active_source,
    )


@router.post(
    "/sync",
    response_model=JobSyncResponse,
    summary="Sync jobs from configured provider-independent feeds into Neon",
)
async def sync_jobs(
    user: CurrentUser,
    session: DbSession,
    payload: JobSyncRequest | None = None,
) -> JobSyncResponse:
    _ = user
    req = payload or JobSyncRequest()
    result = await sync_external_jobs(
        session,
        get_settings(),
        sources=req.sources,
        query=req.query,
        limit_per_provider=req.limit_per_provider,
    )
    return JobSyncResponse(**result)


@router.get(
    "/saved",
    response_model=SavedJobListResponse,
    summary="List saved jobs for the signed-in user",
)
async def get_saved_jobs(user: CurrentUser, session: DbSession) -> SavedJobListResponse:
    items = await list_saved_jobs(session, user.id)
    return SavedJobListResponse(items=items, total=len(items))


@router.post(
    "/{job_id}/save",
    response_model=SavedJobOut,
    status_code=status.HTTP_201_CREATED,
    summary="Save a job to the signed-in user's shortlist",
)
async def save_job(
    job_id: str,
    user: CurrentUser,
    session: DbSession,
    payload: SaveJobRequest | None = None,
) -> SavedJobOut:
    saved = await save_job_for_user(
        session,
        user,
        job_id,
        notes=payload.notes if payload else "",
    )
    if saved is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return SavedJobOut(**saved)


@router.delete(
    "/{job_id}/save",
    response_model=MessageResponse,
    summary="Remove a job from the signed-in user's saved shortlist",
)
async def unsave_job(
    job_id: str,
    user: CurrentUser,
    session: DbSession,
) -> MessageResponse:
    removed = await unsave_job_for_user(session, user.id, job_id)
    if not removed:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Saved job not found"
        )
    return MessageResponse(message="Saved job removed")


@router.get(
    "/{job_id}",
    response_model=JobMatch,
    summary="Get full job details and hybrid compatibility analysis",
)
async def get_job_detail(
    job_id: str,
    user: CurrentUser,
    session: DbSession,
    include_ai: bool = Query(default=False),
) -> JobMatch:
    detail = await get_job_detail_and_analyze(
        session,
        get_settings(),
        user_id=user.id,
        job_identifier=job_id,
        run_ai=include_ai,
    )
    if detail is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return JobMatch(**detail)


@router.post(
    "/{job_id}/analyze-match",
    response_model=JobMatch,
    summary="Run or refresh hybrid + Groq contextual job match analysis",
)
async def analyze_job_match(
    job_id: str,
    user: CurrentUser,
    session: DbSession,
    payload: JobMatchAnalyzeRequest | None = None,
) -> JobMatch:
    run_ai = payload.refresh_ai if payload else True
    detail = await get_job_detail_and_analyze(
        session,
        get_settings(),
        user_id=user.id,
        job_identifier=job_id,
        run_ai=run_ai,
    )
    if detail is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return JobMatch(**detail)
