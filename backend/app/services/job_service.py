"""Job search, provider syncing, and hybrid AI job recommendation service."""

from __future__ import annotations

import logging
import math
import time
from typing import Any
from uuid import UUID

import httpx
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.data.jobs_catalog import JOBS
from app.data.skills_catalog import canonicalize_skills
from app.db.models import Application, Job, JobMatchResult, SavedJob
from app.services.application_service import ensure_curated_jobs_seeded, resolve_job
from app.services.job_matching_service import (
    CandidateContext,
    build_candidate_context,
    generate_groq_match_analysis,
    job_row_to_dict,
    persist_match_result,
    score_job_hybrid,
)
from app.services.job_providers import (
    CuratedJobProvider,
    RemotiveJobProvider,
    build_providers,
    sync_jobs_from_providers,
    upsert_jobs,
)

logger = logging.getLogger(__name__)

DISCLAIMER = (
    "Curated sample roles and synced job feeds for career planning. Hybrid match scores combine "
    "rule-based skills, semantic similarity, experience, education, and optional Groq explanations."
)

LIVE_DISCLAIMER = (
    "Live remote roles fetched from the configured job feed and ranked against your "
    "profile and resume. Verify details directly on the employer's posting."
)

_LIVE_CACHE: dict[str, tuple[float, list[dict]]] = {}


def clear_live_jobs_cache() -> None:
    _LIVE_CACHE.clear()


async def fetch_live_jobs(settings: Settings) -> list[dict]:
    feed_url = settings.live_jobs_feed_url
    if not feed_url:
        return []

    now = time.monotonic()
    cached = _LIVE_CACHE.get(feed_url)
    if cached and (now - cached[0]) < max(0, settings.live_jobs_cache_seconds):
        return cached[1]

    provider = RemotiveJobProvider(feed_url, client_factory=httpx.AsyncClient)
    try:
        items = await provider.fetch_jobs(limit=50)
        normalized = [item.to_legacy_dict() for item in items]
        _LIVE_CACHE[feed_url] = (now, normalized)
        return normalized
    except Exception:  # noqa: BLE001 - fall back to curated jobs if feed fails
        logger.warning("Live job feed fetch failed (%s); falling back to curated roles", feed_url)
        return []


def _format_job_payload(job: dict[str, Any], scored: dict[str, Any]) -> dict[str, Any]:
    return {
        **job,
        "match_score": scored["match_score"],
        "match_label": scored["match_label"],
        "matched_skills": scored["matched_skills"],
        "missing_skills": scored["missing_skills"],
        "experience_compatibility": scored["experience_compatibility"],
        "education_compatibility": scored["education_compatibility"],
        "recommendation_explanation": scored["recommendation_explanation"],
        "score_breakdown": {
            "skill_score": scored["skill_score"],
            "semantic_score": scored["semantic_score"],
            "experience_score": scored["experience_score"],
            "education_score": scored["education_score"],
        },
        "ai_analysis": scored["ai_analysis"],
        "ai_enhanced": bool(scored.get("ai_enhanced", False)),
    }


def _matches_filters(
    job: dict[str, Any],
    *,
    search: str | None = None,
    role: str | None = None,
    company: str | None = None,
    location: str | None = None,
    work_mode: str | None = None,
    remote_only: bool = False,
    level: str | None = None,
    skill_filters: list[str] | None = None,
) -> bool:
    if level and job.get("level") != level:
        return False
    job_mode = job.get("work_mode") or ("remote" if job.get("remote") else "onsite")
    if remote_only and not job.get("remote"):
        return False
    if work_mode and job_mode != work_mode:
        return False
    if role and role.strip().lower() not in f"{job.get('title', '')} {job.get('category', '')}".lower():
        return False
    if company and company.strip().lower() not in str(job.get("company", "")).lower():
        return False
    if location and location.strip().lower() not in str(job.get("location", "")).lower():
        return False

    if skill_filters:
        job_skills = {
            s.lower()
            for s in [*(job.get("required_skills") or []), *(job.get("preferred_skills") or [])]
        }
        wanted = {s.lower() for s in canonicalize_skills(skill_filters)}
        if wanted and not wanted.intersection(job_skills):
            return False

    search_term = (search or "").strip().lower()
    if search_term:
        haystack = " ".join(
            [
                str(job.get("title", "")),
                str(job.get("company", "")),
                str(job.get("location", "")),
                str(job.get("description", "")),
                str(job.get("category", "")),
                *(job.get("required_skills") or []),
                *(job.get("preferred_skills") or []),
            ]
        ).lower()
        if search_term not in haystack:
            return False
    return True


def _sort_results(items: list[dict[str, Any]], sort_by: str, sort_order: str) -> list[dict[str, Any]]:
    reverse = sort_order == "desc"
    if sort_by == "recent":
        return sorted(
            items,
            key=lambda item: (item.get("posted_days_ago", 9999), -item.get("match_score", 0)),
            reverse=not reverse,
        )
    if sort_by == "salary":
        return sorted(
            items,
            key=lambda item: (item.get("salary_max") or item.get("salary_min") or 0, item.get("match_score", 0)),
            reverse=reverse,
        )
    if sort_by == "company":
        return sorted(
            items,
            key=lambda item: (str(item.get("company", "")).lower(), -item.get("match_score", 0)),
            reverse=reverse,
        )
    # Default: match score
    return sorted(
        items,
        key=lambda item: (
            item.get("match_score", 0) if reverse else -item.get("match_score", 0),
            -item.get("posted_days_ago", 9999),
        ),
        reverse=True,
    )


def recommend_jobs(
    user_skills: list[str] | None,
    *,
    search: str | None = None,
    role: str | None = None,
    company: str | None = None,
    location: str | None = None,
    work_mode: str | None = None,
    level: str | None = None,
    remote_only: bool = False,
    skill_filters: list[str] | None = None,
    sort_by: str = "match",
    sort_order: str = "desc",
    page: int = 1,
    page_size: int | None = None,
    limit: int = 20,
    catalog: list[dict] | None = None,
    source: str = "curated",
    candidate: CandidateContext | None = None,
) -> dict[str, Any]:
    skills = canonicalize_skills(user_skills)
    ctx = candidate or CandidateContext(skills=skills)
    if user_skills is not None:
        ctx.skills = skills

    active_catalog = catalog if catalog is not None else JOBS
    results: list[dict[str, Any]] = []
    for raw_job in active_catalog:
        job = {
            "work_mode": raw_job.get("work_mode") or ("remote" if raw_job.get("remote") else "onsite"),
            "source": raw_job.get("source") or source,
            **raw_job,
        }
        if not _matches_filters(
            job,
            search=search,
            role=role,
            company=company,
            location=location,
            work_mode=work_mode,
            remote_only=remote_only,
            level=level,
            skill_filters=skill_filters,
        ):
            continue

        scored = score_job_hybrid(ctx, job)
        results.append(_format_job_payload(job, scored))

    sorted_results = _sort_results(results, sort_by, sort_order)
    effective_size = max(1, min(page_size or limit, 50))
    total = len(sorted_results)
    total_pages = max(1, math.ceil(total / effective_size))
    safe_page = max(1, min(page, total_pages))
    start = (safe_page - 1) * effective_size
    paged = sorted_results[start : start + effective_size]

    return {
        "jobs": paged,
        "total": total,
        "page": safe_page,
        "page_size": effective_size,
        "total_pages": total_pages,
        "profile_skills": ctx.skills,
        "disclaimer": LIVE_DISCLAIMER if source == "live" else DISCLAIMER,
        "source": source,
    }


async def search_jobs_db(
    session: AsyncSession,
    settings: Settings,
    *,
    user_id: UUID,
    candidate_skills: list[str] | None = None,
    search: str | None = None,
    role: str | None = None,
    company: str | None = None,
    location: str | None = None,
    work_mode: str | None = None,
    remote_only: bool = False,
    level: str | None = None,
    skill_filters: list[str] | None = None,
    source: str = "curated",
    sort_by: str = "match",
    sort_order: str = "desc",
    page: int = 1,
    page_size: int = 12,
    include_ai: bool = False,
) -> dict[str, Any]:
    candidate = await build_candidate_context(
        session,
        user_id=user_id,
        override_skills=candidate_skills,
    )

    try:
        await ensure_curated_jobs_seeded(session)
    except SQLAlchemyError as exc:
        await session.rollback()
        logger.warning(
            "Jobs table unavailable (%s); falling back to in-memory hybrid matching. Run 'alembic upgrade head'.",
            exc,
        )
        active_source = "curated"
        catalog = None
        if source == "live":
            live_catalog = await fetch_live_jobs(settings)
            if live_catalog:
                catalog = live_catalog
                active_source = "live"
        result = recommend_jobs(
            candidate.skills,
            search=search,
            role=role,
            company=company,
            location=location,
            work_mode=work_mode,
            level=level,
            remote_only=remote_only,
            skill_filters=skill_filters,
            sort_by=sort_by,
            sort_order=sort_order,
            page=page,
            page_size=page_size,
            catalog=catalog,
            source=active_source,
            candidate=candidate,
        )
        result["available_sources"] = [p.source_name for p in build_providers(settings)]
        return result
    active_source = source
    query_stmt = select(Job).where(Job.is_active.is_(True))
    if source == "live":
        live_items = await fetch_live_jobs(settings)
        if live_items:
            # Keep exact live feed behavior for source=live while persisting normalized items when possible.
            provider = RemotiveJobProvider(
                settings.live_jobs_feed_url or "", client_factory=httpx.AsyncClient
            )
            try:
                normalized_live = await provider.fetch_jobs(limit=50)
                if normalized_live:
                    await upsert_jobs(session, normalized_live)
            except Exception:  # noqa: BLE001
                pass
            result = recommend_jobs(
                candidate.skills,
                search=search,
                role=role,
                company=company,
                location=location,
                work_mode=work_mode,
                level=level,
                remote_only=remote_only,
                skill_filters=skill_filters,
                sort_by=sort_by,
                sort_order=sort_order,
                page=page,
                page_size=page_size,
                catalog=live_items,
                source="live",
                candidate=candidate,
            )
            result["available_sources"] = [
                p.source_name for p in build_providers(settings)
            ]
            return result
        active_source = "curated"

    if active_source != "all":
        query_stmt = query_stmt.where(Job.source == active_source)

    db_jobs = (await session.execute(query_stmt)).scalars().all()
    if not db_jobs and active_source not in {"curated", "all"}:
        await sync_jobs_from_providers(session, settings, sources=[active_source], limit_per_provider=25)
        db_jobs = (await session.execute(query_stmt)).scalars().all()
        if not db_jobs:
            active_source = "curated"
            db_jobs = (
                await session.execute(
                    select(Job).where(Job.is_active.is_(True), Job.source == "curated")
                )
            ).scalars().all()

    saved_job_ids = set(
        (await session.execute(select(SavedJob.job_id).where(SavedJob.user_id == user_id)))
        .scalars()
        .all()
    )
    app_rows = (
        await session.execute(select(Application).where(Application.user_id == user_id))
    ).scalars().all()
    app_by_job = {app.job_id: app for app in app_rows}

    cached_rows = (
        await session.execute(
            select(JobMatchResult).where(JobMatchResult.user_id == user_id)
        )
    ).scalars().all()
    cached_by_job = {row.job_id: row for row in cached_rows}

    results: list[dict[str, Any]] = []
    for row in db_jobs:
        job_dict = job_row_to_dict(row)
        if not _matches_filters(
            job_dict,
            search=search,
            role=role,
            company=company,
            location=location,
            work_mode=work_mode,
            remote_only=remote_only,
            level=level,
            skill_filters=skill_filters,
        ):
            continue

        cached = cached_by_job.get(row.id)
        if cached is not None and cached.profile_fingerprint == candidate.fingerprint and candidate_skills is None:
            scored = {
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
        else:
            scored = score_job_hybrid(candidate, job_dict)

        payload = _format_job_payload(job_dict, scored)
        app = app_by_job.get(row.id)
        payload["is_saved"] = row.id in saved_job_ids
        payload["application_status"] = app.status if app else None
        payload["application_id"] = str(app.id) if app else None
        payload["_db_id"] = row.id
        results.append(payload)

    sorted_results = _sort_results(results, sort_by, sort_order)
    effective_size = max(1, min(page_size, 50))
    total = len(sorted_results)
    total_pages = max(1, math.ceil(total / effective_size))
    safe_page = max(1, min(page, total_pages))
    start = (safe_page - 1) * effective_size
    paged = sorted_results[start : start + effective_size]

    if include_ai and settings.groq_configured:
        for item in paged[:3]:
            if item.get("ai_enhanced"):
                continue
            db_id = item.get("_db_id")
            enhanced = await generate_groq_match_analysis(candidate, item, {
                "match_score": item["match_score"],
                "match_label": item["match_label"],
                **item["score_breakdown"],
                "matched_skills": item["matched_skills"],
                "missing_skills": item["missing_skills"],
                "experience_compatibility": item["experience_compatibility"],
                "education_compatibility": item["education_compatibility"],
                "recommendation_explanation": item["recommendation_explanation"],
                "ai_analysis": item["ai_analysis"],
                "ai_enhanced": False,
            }, settings)
            item["recommendation_explanation"] = enhanced["recommendation_explanation"]
            item["ai_analysis"] = enhanced["ai_analysis"]
            item["ai_enhanced"] = enhanced["ai_enhanced"]
            if db_id is not None and candidate_skills is None:
                await persist_match_result(
                    session,
                    user_id=user_id,
                    job_id=db_id,
                    candidate=candidate,
                    result=enhanced,
                )

    for item in paged:
        item.pop("_db_id", None)
        item.pop("db_id", None)

    available_sources = ["all", *[p.source_name for p in build_providers(settings)]]
    return {
        "jobs": paged,
        "total": total,
        "page": safe_page,
        "page_size": effective_size,
        "total_pages": total_pages,
        "profile_skills": candidate.skills,
        "disclaimer": LIVE_DISCLAIMER if active_source == "live" else DISCLAIMER,
        "source": active_source,
        "available_sources": available_sources,
    }


async def get_job_detail_and_analyze(
    session: AsyncSession,
    settings: Settings,
    *,
    user_id: UUID,
    job_identifier: str,
    run_ai: bool = False,
) -> dict[str, Any] | None:
    job = await resolve_job(session, job_identifier)
    if job is None:
        return None

    candidate = await build_candidate_context(session, user_id=user_id)
    job_dict = job_row_to_dict(job)

    cached = (
        await session.execute(
            select(JobMatchResult).where(
                JobMatchResult.user_id == user_id,
                JobMatchResult.job_id == job.id,
            )
        )
    ).scalar_one_or_none()

    if (
        cached is not None
        and cached.profile_fingerprint == candidate.fingerprint
        and (not run_ai or cached.ai_enhanced)
    ):
        scored = {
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
    else:
        scored = score_job_hybrid(candidate, job_dict)
        if run_ai and settings.groq_configured:
            scored = await generate_groq_match_analysis(candidate, job_dict, scored, settings)
        await persist_match_result(
            session,
            user_id=user_id,
            job_id=job.id,
            candidate=candidate,
            result=scored,
        )

    saved_exists = (
        await session.execute(
            select(SavedJob.id).where(SavedJob.user_id == user_id, SavedJob.job_id == job.id)
        )
    ).scalar_one_or_none() is not None
    app = (
        await session.execute(
            select(Application).where(Application.user_id == user_id, Application.job_id == job.id)
        )
    ).scalar_one_or_none()

    payload = _format_job_payload(job_dict, scored)
    payload.pop("db_id", None)
    payload["is_saved"] = saved_exists
    payload["application_status"] = app.status if app else None
    payload["application_id"] = str(app.id) if app else None
    return payload


async def sync_external_jobs(
    session: AsyncSession,
    settings: Settings,
    *,
    sources: list[str] | None = None,
    query: str | None = None,
    limit_per_provider: int = 25,
) -> dict[str, Any]:
    return await sync_jobs_from_providers(
        session,
        settings,
        sources=sources,
        query=query,
        limit_per_provider=limit_per_provider,
    )


async def seed_curated_only(session: AsyncSession) -> dict[str, int]:
    items = await CuratedJobProvider().fetch_jobs(limit=50)
    return await upsert_jobs(session, items)
