"""Dashboard and progress analytics aggregation."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.data.skills_catalog import canonicalize_skills
from app.db.models import CalendarEvent, Profile, Resume, Roadmap
from app.schemas.analytics import DashboardSummary
from app.schemas.calendar import CalendarEventOut

SKILL_CATEGORIES = {
    "Frontend": {
        "html/css", "javascript", "typescript", "react", "next.js", "vue", "angular",
        "tailwind css", "vite", "accessibility", "performance",
    },
    "Backend": {
        "python", "fastapi", "node.js", "express", "sql", "postgresql", "rest apis",
        "graphql", "authentication", "caching", "redis",
    },
    "Data & AI": {
        "data analysis", "pandas", "statistics", "machine learning", "scikit-learn",
        "pytorch", "nlp", "model evaluation", "a/b testing", "tableau", "power bi",
        "dbt", "excel", "data visualization", "jupyter", "mlops",
    },
    "Infrastructure": {
        "linux", "docker", "ci/cd", "cloud (aws)", "networking", "kubernetes",
        "terraform", "monitoring", "security", "git",
    },
    "Product & Design": {
        "product strategy", "user research", "roadmapping", "analytics", "communication",
        "stakeholder management", "agile", "go-to-market", "ux design", "figma",
        "prototyping", "visual design", "design systems", "usability testing",
        "interaction design", "jira", "notion", "maze", "storytelling",
    },
}


def _to_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _profile_completion(profile: Profile) -> int:
    checks = [
        (bool(profile.full_name), 15),
        (bool(profile.headline), 10),
        (bool(profile.target_role), 15),
        (bool(profile.location), 5),
        (bool(profile.bio), 10),
        (bool(profile.skills), 25),
        (bool(profile.avatar_url), 5),
        (bool(profile.email), 15),
    ]
    return sum(weight for present, weight in checks if present)


def _week_start(value: date) -> date:
    return value - timedelta(days=value.weekday())


def _roadmap_progress(items: list[dict] | None) -> tuple[int, int]:
    total = 0
    completed = 0
    for stage in items or []:
        for task in stage.get("tasks", []):
            total += 1
            if task.get("completed"):
                completed += 1
    return total, completed


def _recommendations(
    profile: Profile,
    completion: int,
    resume: dict,
    roadmap: dict,
    upcoming_count: int,
) -> list[str]:
    tips: list[str] = []
    if completion < 70:
        tips.append("Complete your profile — add a headline, target role and at least five skills.")
    if resume["count"] == 0:
        tips.append("Upload your resume to get an ATS score and targeted improvement tips.")
    elif resume["best_score"] < 70:
        tips.append("Your best resume score is below 70 — apply the analyzer suggestions and re-upload.")
    if not roadmap["active"]:
        tips.append("Generate a learning roadmap to turn skill gaps into a weekly plan.")
    elif roadmap["progress_pct"] < 40:
        tips.append("Schedule two focused learning blocks this week to build roadmap momentum.")
    if upcoming_count == 0:
        tips.append("Add a learning session or application deadline to your calendar.")
    if len(profile.skills or []) < 5:
        tips.append("Add your current skills so job matches and skill gaps become more accurate.")
    if not tips:
        tips.append("Keep momentum: apply to two well-matched roles and review your roadmap this week.")
    return tips[:5]


async def build_dashboard_summary(
    session: AsyncSession, profile: Profile
) -> DashboardSummary:
    now = datetime.now(UTC)
    today = now.date()

    resume_count = int(
        (await session.execute(select(func.count()).select_from(Resume).where(Resume.user_id == profile.id)))
        .scalar_one()
        or 0
    )
    best_score = int(
        (
            await session.execute(
                select(func.max(Resume.ats_score)).where(Resume.user_id == profile.id)
            )
        ).scalar_one()
        or 0
    )
    latest_resume = (
        await session.execute(
            select(Resume)
            .where(Resume.user_id == profile.id)
            .order_by(Resume.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    resume_trend_rows = (
        await session.execute(
            select(Resume)
            .where(Resume.user_id == profile.id)
            .order_by(Resume.created_at.asc())
            .limit(25)
        )
    ).scalars().all()
    ats_trend = [
        {
            "label": (
                _to_utc(item.created_at).strftime("%b %d") if _to_utc(item.created_at) else "—"
            ),
            "score": item.ats_score,
            "date": _to_utc(item.created_at) or now,
        }
        for item in resume_trend_rows[-8:]
    ]

    latest_roadmap = (
        await session.execute(
            select(Roadmap)
            .where(Roadmap.user_id == profile.id)
            .order_by(Roadmap.updated_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    total_tasks, completed_tasks = _roadmap_progress(latest_roadmap.items if latest_roadmap else [])
    roadmap_pct = round((completed_tasks / total_tasks) * 100) if total_tasks else 0

    upcoming = (
        await session.execute(
            select(CalendarEvent)
            .where(
                CalendarEvent.user_id == profile.id,
                CalendarEvent.event_date >= today,
                CalendarEvent.completed.is_(False),
            )
            .order_by(CalendarEvent.event_date.asc(), CalendarEvent.start_time.asc())
            .limit(5)
        )
    ).scalars().all()
    upcoming_count = len(upcoming)
    next_event = CalendarEventOut.model_validate(upcoming[0]) if upcoming else None

    window_start = today - timedelta(days=41)
    activity_start = datetime.combine(window_start, datetime.min.time(), tzinfo=UTC)
    activity_resumes = (
        await session.execute(
            select(Resume.created_at).where(
                Resume.user_id == profile.id, Resume.created_at >= activity_start
            )
        )
    ).scalars().all()
    activity_events = (
        await session.execute(
            select(CalendarEvent.created_at).where(
                CalendarEvent.user_id == profile.id, CalendarEvent.created_at >= activity_start
            )
        )
    ).scalars().all()
    activity_roadmaps = (
        await session.execute(
            select(Roadmap.created_at).where(
                Roadmap.user_id == profile.id, Roadmap.created_at >= activity_start
            )
        )
    ).scalars().all()

    buckets: dict[date, dict[str, int]] = {}
    first_week = _week_start(window_start)
    for index in range(6):
        bucket_start = first_week + timedelta(days=7 * index)
        buckets[bucket_start] = {"resumes": 0, "events": 0, "roadmaps": 0}

    def add_activity(values: list[datetime | None], key: str) -> None:
        for value in values:
            utc_value = _to_utc(value)
            if not utc_value:
                continue
            bucket = _week_start(utc_value.date())
            if bucket in buckets:
                buckets[bucket][key] += 1

    add_activity(activity_resumes, "resumes")
    add_activity(activity_events, "events")
    add_activity(activity_roadmaps, "roadmaps")

    activity = []
    for bucket_start in sorted(buckets):
        counts = buckets[bucket_start]
        total = counts["resumes"] + counts["events"] + counts["roadmaps"]
        activity.append(
            {
                "label": bucket_start.strftime("%b %d"),
                "start_date": bucket_start,
                "resumes": counts["resumes"],
                "events": counts["events"],
                "roadmaps": counts["roadmaps"],
                "total": total,
            }
        )

    canonical_skills = canonicalize_skills(profile.skills or [])
    category_counts: Counter[str] = Counter()
    for skill in canonical_skills:
        key = skill.lower()
        for category, members in SKILL_CATEGORIES.items():
            if key in members:
                category_counts[category] += 1
                break
        else:
            category_counts["Other"] += 1
    skill_breakdown = [
        {"category": category, "count": count}
        for category, count in sorted(category_counts.items(), key=lambda item: -item[1])
    ]

    completion = _profile_completion(profile)
    roadmap_summary = {
        "active": latest_roadmap is not None,
        "target_role": latest_roadmap.target_role if latest_roadmap else "",
        "total_tasks": total_tasks,
        "completed_tasks": completed_tasks,
        "progress_pct": roadmap_pct,
    }
    resume_summary = {
        "count": resume_count,
        "best_score": best_score,
        "latest_score": latest_resume.ats_score if latest_resume else 0,
        "latest_at": _to_utc(latest_resume.created_at) if latest_resume else None,
    }

    return DashboardSummary(
        profile_completion=completion,
        skills_tracked=len(canonical_skills),
        target_role=profile.target_role,
        resume=resume_summary,
        roadmap=roadmap_summary,
        calendar={"upcoming_count": upcoming_count, "next_event": next_event},
        activity=activity,
        ats_trend=ats_trend,
        skill_breakdown=skill_breakdown,
        recommendations=_recommendations(
            profile, completion, resume_summary, roadmap_summary, upcoming_count
        ),
        generated_at=now,
    )
