"""Saved jobs and application tracker persistence services (strictly user-scoped)."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import AuthenticatedUser
from app.db.models import Application, Job, JobMatchResult, SavedJob
from app.services.job_matching_service import (
    build_candidate_context,
    job_row_to_dict,
    score_job_hybrid,
)
from app.services.job_providers import CuratedJobProvider, upsert_jobs
from app.services.notification_service import create_notification
from app.services.profile_service import get_or_create_profile

logger = logging.getLogger(__name__)

ApplicationStatus = Literal["saved", "applied", "interviewing", "selected", "rejected"]


async def ensure_curated_jobs_seeded(session: AsyncSession) -> None:
    """Seed curated catalog jobs into the jobs table if not yet present."""
    existing = (
        await session.execute(select(Job.id).where(Job.source == "curated").limit(1))
    ).scalar_one_or_none()
    if existing is None:
        items = await CuratedJobProvider().fetch_jobs(limit=50)
        await upsert_jobs(session, items)


async def resolve_job(session: AsyncSession, job_identifier: str) -> Job | None:
    """Resolve a job by UUID primary key or external_id."""
    await ensure_curated_jobs_seeded(session)
    try:
        parsed_uuid = UUID(str(job_identifier))
        row = await session.get(Job, parsed_uuid)
        if row is not None:
            return row
    except ValueError:
        pass

    return (
        await session.execute(
            select(Job).where(Job.external_id == str(job_identifier)).limit(1)
        )
    ).scalar_one_or_none()


async def _enrich_job_payload(
    session: AsyncSession,
    user_id: UUID,
    job: Job,
    candidate_cache: dict[str, Any] | None = None,
) -> dict[str, Any]:
    job_dict = job_row_to_dict(job)
    cached = (
        await session.execute(
            select(JobMatchResult).where(
                JobMatchResult.user_id == user_id,
                JobMatchResult.job_id == job.id,
            )
        )
    ).scalar_one_or_none()

    if cached is not None:
        job_dict.update(
            {
                "match_score": cached.match_score,
                "match_label": (
                    "Strong match"
                    if cached.match_score >= 75
                    else "Good match"
                    if cached.match_score >= 50
                    else "Stretch role"
                    if cached.match_score >= 25
                    else "Explore"
                ),
                "skill_score": cached.skill_score,
                "semantic_score": cached.semantic_score,
                "experience_score": cached.experience_score,
                "education_score": cached.education_score,
                "matched_skills": list(cached.matched_skills or []),
                "missing_skills": list(cached.missing_skills or []),
                "experience_compatibility": cached.experience_compatibility,
                "education_compatibility": cached.education_compatibility,
                "recommendation_explanation": cached.recommendation_explanation,
                "ai_analysis": dict(cached.ai_analysis or {}),
                "ai_enhanced": cached.ai_enhanced,
            }
        )
        return job_dict

    candidate = candidate_cache.get("ctx") if candidate_cache else None
    if candidate is None:
        candidate = await build_candidate_context(session, user_id=user_id)
        if candidate_cache is not None:
            candidate_cache["ctx"] = candidate
    scored = score_job_hybrid(candidate, job_dict)
    job_dict.update(scored)
    return job_dict


async def list_saved_jobs(session: AsyncSession, user_id: UUID) -> list[dict[str, Any]]:
    try:
        rows = (
            await session.execute(
                select(SavedJob, Job)
                .join(Job, SavedJob.job_id == Job.id)
                .where(SavedJob.user_id == user_id)
                .order_by(SavedJob.created_at.desc())
            )
        ).all()
    except SQLAlchemyError as exc:
        await session.rollback()
        logger.warning("Saved jobs table unavailable (%s); returning empty list", exc)
        return []

    app_rows = (
        await session.execute(
            select(Application).where(Application.user_id == user_id)
        )
    ).scalars().all()
    app_by_job = {app.job_id: app for app in app_rows}

    candidate_cache: dict[str, Any] = {}
    items: list[dict[str, Any]] = []
    for saved, job in rows:
        enriched = await _enrich_job_payload(session, user_id, job, candidate_cache)
        app = app_by_job.get(job.id)
        enriched["is_saved"] = True
        enriched["application_status"] = app.status if app else None
        enriched["application_id"] = str(app.id) if app else None
        items.append(
            {
                "id": saved.id,
                "job_id": job.id,
                "notes": saved.notes,
                "saved_at": saved.created_at,
                "job": enriched,
            }
        )
    return items


async def save_job_for_user(
    session: AsyncSession,
    user: AuthenticatedUser,
    job_identifier: str,
    *,
    notes: str = "",
) -> dict[str, Any] | None:
    await get_or_create_profile(session, user)
    job = await resolve_job(session, job_identifier)
    if job is None:
        return None

    existing = (
        await session.execute(
            select(SavedJob).where(
                SavedJob.user_id == user.id,
                SavedJob.job_id == job.id,
            )
        )
    ).scalar_one_or_none()

    if existing is None:
        saved = SavedJob(user_id=user.id, job_id=job.id, notes=notes.strip())
        session.add(saved)
        await session.commit()
        await session.refresh(saved)
    else:
        if notes.strip():
            existing.notes = notes.strip()
            await session.commit()
            await session.refresh(existing)
        saved = existing

    enriched = await _enrich_job_payload(session, user.id, job)
    app = (
        await session.execute(
            select(Application).where(
                Application.user_id == user.id,
                Application.job_id == job.id,
            )
        )
    ).scalar_one_or_none()
    enriched["is_saved"] = True
    enriched["application_status"] = app.status if app else None
    enriched["application_id"] = str(app.id) if app else None

    return {
        "id": saved.id,
        "job_id": job.id,
        "notes": saved.notes,
        "saved_at": saved.created_at,
        "job": enriched,
    }


async def unsave_job_for_user(
    session: AsyncSession,
    user_id: UUID,
    job_identifier: str,
) -> bool:
    job = await resolve_job(session, job_identifier)
    if job is None:
        return False

    saved = (
        await session.execute(
            select(SavedJob).where(
                SavedJob.user_id == user_id,
                SavedJob.job_id == job.id,
            )
        )
    ).scalar_one_or_none()
    if saved is None:
        return False
    await session.delete(saved)
    await session.commit()
    return True


async def list_applications(
    session: AsyncSession,
    user_id: UUID,
    *,
    status_filter: str | None = None,
) -> dict[str, Any]:
    try:
        rows = (
            await session.execute(
                select(Application, Job)
                .join(Job, Application.job_id == Job.id)
                .where(Application.user_id == user_id)
                .order_by(Application.updated_at.desc())
            )
        ).all()
    except SQLAlchemyError as exc:
        await session.rollback()
        logger.warning("Applications table unavailable (%s); returning empty list", exc)
        return {
            "items": [],
            "total": 0,
            "summary": {
                "saved": 0,
                "applied": 0,
                "interviewing": 0,
                "selected": 0,
                "rejected": 0,
            },
        }

    saved_ids = set(
        (
            await session.execute(
                select(SavedJob.job_id).where(SavedJob.user_id == user_id)
            )
        )
        .scalars()
        .all()
    )

    counts: dict[str, int] = {
        "saved": 0,
        "applied": 0,
        "interviewing": 0,
        "selected": 0,
        "rejected": 0,
    }
    candidate_cache: dict[str, Any] = {}
    items: list[dict[str, Any]] = []

    for app, job in rows:
        counts[app.status] = counts.get(app.status, 0) + 1
        if status_filter and app.status != status_filter:
            continue
        enriched = await _enrich_job_payload(session, user_id, job, candidate_cache)
        enriched["is_saved"] = job.id in saved_ids
        enriched["application_status"] = app.status
        enriched["application_id"] = str(app.id)
        items.append(
            {
                "id": app.id,
                "job_id": job.id,
                "status": app.status,
                "notes": app.notes,
                "applied_at": app.applied_at,
                "interview_date": app.interview_date,
                "created_at": app.created_at,
                "updated_at": app.updated_at,
                "job": enriched,
            }
        )

    return {
        "items": items,
        "total": len(items),
        "summary": counts,
    }


async def upsert_application(
    session: AsyncSession,
    user: AuthenticatedUser,
    job_identifier: str,
    *,
    status: ApplicationStatus = "applied",
    notes: str = "",
    applied_at: datetime | None = None,
    interview_date: datetime | None = None,
) -> dict[str, Any] | None:
    await get_or_create_profile(session, user)
    job = await resolve_job(session, job_identifier)
    if job is None:
        return None

    existing = (
        await session.execute(
            select(Application).where(
                Application.user_id == user.id,
                Application.job_id == job.id,
            )
        )
    ).scalar_one_or_none()

    effective_applied_at = applied_at
    if effective_applied_at is None and status in {"applied", "interviewing", "selected"}:
        effective_applied_at = datetime.now(UTC)

    if existing is None:
        app = Application(
            user_id=user.id,
            job_id=job.id,
            status=status,
            notes=notes.strip(),
            applied_at=effective_applied_at,
            interview_date=interview_date,
        )
        session.add(app)
        status_changed = True
    else:
        status_changed = existing.status != status
        existing.status = status
        if notes is not None:
            existing.notes = notes.strip()
        if effective_applied_at is not None and existing.applied_at is None:
            existing.applied_at = effective_applied_at
        elif applied_at is not None:
            existing.applied_at = applied_at
        if interview_date is not None:
            existing.interview_date = interview_date
        app = existing

    if status_changed:
        severity = (
            "success" if status in {"selected", "interviewing"} else "info"
        )
        await create_notification(
            session,
            user_id=user.id,
            notification_type="application_update",
            severity=severity,
            title=f"Application {status}: {job.title}"[:160],
            message=f"Your application at {job.company} is now marked '{status}'.",
            action_url="/app/jobs",
            dedupe_key=None,
            metadata={"job_id": str(job.id), "status": status},
        )

    await session.commit()
    await session.refresh(app)

    saved_exists = (
        await session.execute(
            select(SavedJob.id).where(
                SavedJob.user_id == user.id,
                SavedJob.job_id == job.id,
            )
        )
    ).scalar_one_or_none() is not None
    enriched = await _enrich_job_payload(session, user.id, job)
    enriched["is_saved"] = saved_exists
    enriched["application_status"] = app.status
    enriched["application_id"] = str(app.id)

    return {
        "id": app.id,
        "job_id": job.id,
        "status": app.status,
        "notes": app.notes,
        "applied_at": app.applied_at,
        "interview_date": app.interview_date,
        "created_at": app.created_at,
        "updated_at": app.updated_at,
        "job": enriched,
    }


async def update_application_by_id(
    session: AsyncSession,
    user_id: UUID,
    application_id: UUID,
    *,
    status: ApplicationStatus | None = None,
    notes: str | None = None,
    applied_at: datetime | None = None,
    interview_date: datetime | None = None,
    clear_interview_date: bool = False,
) -> dict[str, Any] | None:
    row = (
        await session.execute(
            select(Application, Job)
            .join(Job, Application.job_id == Job.id)
            .where(Application.id == application_id, Application.user_id == user_id)
        )
    ).first()
    if row is None:
        return None
    app, job = row

    prev_status = app.status
    if status is not None:
        app.status = status
        if status in {"applied", "interviewing", "selected"} and app.applied_at is None and applied_at is None:
            app.applied_at = datetime.now(UTC)
    if notes is not None:
        app.notes = notes.strip()
    if applied_at is not None:
        app.applied_at = applied_at
    if clear_interview_date:
        app.interview_date = None
    elif interview_date is not None:
        app.interview_date = interview_date

    if status is not None and status != prev_status:
        severity = "success" if status in {"selected", "interviewing"} else "info"
        await create_notification(
            session,
            user_id=user_id,
            notification_type="application_update",
            severity=severity,
            title=f"Application {status}: {job.title}"[:160],
            message=f"Updated {job.company} application status from '{prev_status}' to '{status}'.",
            action_url="/app/jobs",
            dedupe_key=None,
            metadata={"application_id": str(app.id), "status": status},
        )

    await session.commit()
    await session.refresh(app)

    saved_exists = (
        await session.execute(
            select(SavedJob.id).where(
                SavedJob.user_id == user_id,
                SavedJob.job_id == job.id,
            )
        )
    ).scalar_one_or_none() is not None
    enriched = await _enrich_job_payload(session, user_id, job)
    enriched["is_saved"] = saved_exists
    enriched["application_status"] = app.status
    enriched["application_id"] = str(app.id)

    return {
        "id": app.id,
        "job_id": job.id,
        "status": app.status,
        "notes": app.notes,
        "applied_at": app.applied_at,
        "interview_date": app.interview_date,
        "created_at": app.created_at,
        "updated_at": app.updated_at,
        "job": enriched,
    }


async def delete_application_by_id(
    session: AsyncSession,
    user_id: UUID,
    application_id: UUID,
) -> bool:
    app = (
        await session.execute(
            select(Application).where(
                Application.id == application_id,
                Application.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if app is None:
        return False
    await session.delete(app)
    await session.commit()
    return True
