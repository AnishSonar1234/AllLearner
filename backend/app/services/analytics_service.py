"""Dashboard and progress analytics aggregation across all career modules."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.data.skills_catalog import canonicalize_skills
from app.db.models import (
    Application,
    CalendarEvent,
    Job,
    JobMatchResult,
    LearningRoadmap,
    Profile,
    Resume,
    Roadmap,
    RoadmapModule,
    SavedJob,
    SkillAssessment,
    StudySession,
    UserProgress,
)
from app.schemas.analytics import (
    ApplicationsStatsSummary,
    DashboardSummary,
    JobsStatsSummary,
    LearningHoursSummary,
    SkillCompletionSummary,
    WeeklyProductivityPoint,
)
from app.schemas.calendar import CalendarEventOut
from app.services.notification_service import (
    count_unread_notifications,
    get_user_timezone,
    safe_zoneinfo,
    sync_calendar_and_deadline_notifications,
)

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
    missed_count: int,
    apps_total: int,
) -> list[str]:
    tips: list[str] = []
    if missed_count > 0:
        tips.append(
            f"You have {missed_count} missed task(s) — open Calendar and click Recover Missed Tasks."
        )
    if completion < 70:
        tips.append("Complete your profile — add a headline, target role and at least five skills.")
    if resume["count"] == 0:
        tips.append("Upload your resume to get an ATS score and targeted improvement tips.")
    elif resume["best_score"] < 70:
        tips.append("Your best resume score is below 70 — apply the analyzer suggestions and re-upload.")
    if not roadmap["active"]:
        tips.append("Generate a learning roadmap to turn skill gaps into a weekly plan.")
    elif roadmap["progress_pct"] < 40:
        tips.append("Use the AI Timetable Generator to block focused learning sessions this week.")
    if apps_total == 0:
        tips.append("Review recommended jobs and track your first application.")
    if upcoming_count == 0:
        tips.append("Add a learning session or application deadline to your calendar.")
    if len(profile.skills or []) < 5:
        tips.append("Add your current skills so job matches and skill gaps become more accurate.")
    if not tips:
        tips.append("Keep momentum: apply to two well-matched roles and complete one study session today.")
    return tips[:5]


async def build_dashboard_summary(
    session: AsyncSession, profile: Profile
) -> DashboardSummary:
    # Keep upcoming/missed status and notifications fresh when dashboard loads.
    await sync_calendar_and_deadline_notifications(session, user_id=profile.id)

    tz_name = await get_user_timezone(session, profile.id)
    tz = safe_zoneinfo(tz_name)
    now = datetime.now(UTC)
    today = datetime.now(tz).date()
    this_week_start = _week_start(today)
    this_week_end = this_week_start + timedelta(days=6)

    # 1. Resume analytics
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

    # 2. Recommended jobs & saved jobs
    match_rows = (
        await session.execute(
            select(JobMatchResult.match_score).where(JobMatchResult.user_id == profile.id)
        )
    ).scalars().all()
    recommended_count = len(match_rows)
    if recommended_count == 0:
        recommended_count = int(
            (await session.execute(select(func.count()).select_from(Job).where(Job.is_active.is_(True))))
            .scalar_one()
            or 0
        )
    saved_jobs_count = int(
        (await session.execute(select(func.count()).select_from(SavedJob).where(SavedJob.user_id == profile.id)))
        .scalar_one()
        or 0
    )
    jobs_summary = JobsStatsSummary(
        recommended_count=recommended_count,
        saved_count=saved_jobs_count,
        top_match_score=max(match_rows) if match_rows else 0,
        avg_match_score=round(sum(match_rows) / len(match_rows)) if match_rows else 0,
    )

    # 3. Applications & interview progress
    app_rows = (
        await session.execute(
            select(Application).where(Application.user_id == profile.id)
        )
    ).scalars().all()
    status_counts: Counter[str] = Counter(row.status for row in app_rows)
    upcoming_interviews = sum(
        1
        for row in app_rows
        if row.interview_date and (_to_utc(row.interview_date) or now) >= now - timedelta(hours=2)
    )
    applied_funnel = (
        status_counts["applied"] + status_counts["interviewing"] + status_counts["selected"] + status_counts["rejected"]
    )
    interview_reached = status_counts["interviewing"] + status_counts["selected"]
    applications_summary = ApplicationsStatsSummary(
        total=len(app_rows),
        saved=status_counts["saved"],
        applied=status_counts["applied"],
        interviewing=status_counts["interviewing"],
        selected=status_counts["selected"],
        rejected=status_counts["rejected"],
        upcoming_interviews=upcoming_interviews,
        interview_rate_pct=round((interview_reached / applied_funnel) * 100) if applied_funnel else 0,
    )

    # 4. Learning Roadmap (prefer Week 5 LearningRoadmap, fallback legacy Roadmap)
    planner_roadmap = (
        await session.execute(
            select(LearningRoadmap)
            .where(LearningRoadmap.user_id == profile.id, LearningRoadmap.is_active.is_(True))
            .order_by(LearningRoadmap.updated_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    roadmap_active = False
    roadmap_target_role = ""
    total_tasks = 0
    completed_tasks = 0
    roadmap_pct = 0

    if planner_roadmap is not None:
        roadmap_active = True
        roadmap_target_role = planner_roadmap.target_role
        mods = (
            await session.execute(
                select(RoadmapModule).where(
                    RoadmapModule.roadmap_id == planner_roadmap.id,
                    RoadmapModule.user_id == profile.id,
                )
            )
        ).scalars().all()
        for mod in mods:
            tasks = mod.daily_tasks or []
            total_tasks += len(tasks)
            completed_tasks += sum(1 for t in tasks if isinstance(t, dict) and t.get("completed"))
        roadmap_pct = planner_roadmap.progress_pct
    else:
        latest_roadmap = (
            await session.execute(
                select(Roadmap)
                .where(Roadmap.user_id == profile.id)
                .order_by(Roadmap.updated_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if latest_roadmap is not None:
            roadmap_active = True
            roadmap_target_role = latest_roadmap.target_role
            total_tasks, completed_tasks = _roadmap_progress(latest_roadmap.items)
            roadmap_pct = round((completed_tasks / total_tasks) * 100) if total_tasks else 0

    # 5. Skill completion percentage
    assessments = (
        await session.execute(
            select(SkillAssessment).where(SkillAssessment.user_id == profile.id)
        )
    ).scalars().all()
    prof_counts: Counter[str] = Counter(row.proficiency for row in assessments)
    confirmed_count = sum(1 for row in assessments if row.user_confirmed)
    if assessments:
        score_map = {"strong": 100, "intermediate": 65, "beginner": 30, "missing": 0}
        skill_pct = round(
            sum(score_map.get(row.proficiency, 0) for row in assessments) / len(assessments)
        )
    else:
        skill_pct = roadmap_pct
    skill_completion_summary = SkillCompletionSummary(
        completion_pct=skill_pct,
        confirmed_skills=confirmed_count,
        strong_skills=prof_counts["strong"],
        intermediate_skills=prof_counts["intermediate"],
        beginner_skills=prof_counts["beginner"],
        missing_skills=prof_counts["missing"],
    )

    # 6. Calendar upcoming & missed events
    upcoming_events = (
        await session.execute(
            select(CalendarEvent)
            .where(
                CalendarEvent.user_id == profile.id,
                CalendarEvent.event_date >= today,
                CalendarEvent.completed.is_(False),
                CalendarEvent.status != "missed",
            )
            .order_by(CalendarEvent.event_date.asc(), CalendarEvent.start_time.asc())
            .limit(6)
        )
    ).scalars().all()
    upcoming_count = int(
        (
            await session.execute(
                select(func.count())
                .select_from(CalendarEvent)
                .where(
                    CalendarEvent.user_id == profile.id,
                    CalendarEvent.event_date >= today,
                    CalendarEvent.completed.is_(False),
                    CalendarEvent.status != "missed",
                )
            )
        ).scalar_one()
        or 0
    )
    missed_count = int(
        (
            await session.execute(
                select(func.count())
                .select_from(CalendarEvent)
                .where(
                    CalendarEvent.user_id == profile.id,
                    CalendarEvent.completed.is_(False),
                    CalendarEvent.status == "missed",
                )
            )
        ).scalar_one()
        or 0
    )
    upcoming_outs = [CalendarEventOut.model_validate(ev) for ev in upcoming_events]
    next_event = upcoming_outs[0] if upcoming_outs else None

    # 7. Learning hours from study_sessions + user_progress
    study_sessions = (
        await session.execute(
            select(StudySession).where(StudySession.user_id == profile.id)
        )
    ).scalars().all()
    progress_rows = (
        await session.execute(
            select(UserProgress).where(UserProgress.user_id == profile.id)
        )
    ).scalars().all()

    session_actual_minutes = sum(
        s.actual_minutes if s.actual_minutes > 0 else (s.planned_minutes if s.status == "completed" else 0)
        for s in study_sessions
        if s.status == "completed" or s.actual_minutes > 0
    )
    progress_hours_total = sum(float(p.hours_spent or 0.0) for p in progress_rows)
    total_learning_hours = round((session_actual_minutes / 60.0) + progress_hours_total, 1)

    week_actual_minutes = sum(
        s.actual_minutes if s.actual_minutes > 0 else (s.planned_minutes if s.status == "completed" else 0)
        for s in study_sessions
        if this_week_start <= s.session_date <= this_week_end
        and (s.status == "completed" or s.actual_minutes > 0)
    )
    week_planned_minutes = sum(
        s.planned_minutes
        for s in study_sessions
        if this_week_start <= s.session_date <= this_week_end and s.status != "cancelled"
    )
    week_progress_hours = sum(
        float(p.hours_spent or 0.0)
        for p in progress_rows
        if p.completed_at and this_week_start <= (_to_utc(p.completed_at) or now).date() <= this_week_end
    )
    learning_summary = LearningHoursSummary(
        total_hours=total_learning_hours,
        this_week_hours=round((week_actual_minutes / 60.0) + week_progress_hours, 1),
        planned_this_week_hours=round(week_planned_minutes / 60.0, 1),
        completed_sessions=sum(1 for s in study_sessions if s.status == "completed"),
        missed_sessions=sum(1 for s in study_sessions if s.status == "missed"),
        scheduled_sessions=sum(
            1 for s in study_sessions if s.status in {"scheduled", "rescheduled"}
        ),
    )

    # 8. Activity & weekly productivity over last 6 weeks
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
    activity_planner_roadmaps = (
        await session.execute(
            select(LearningRoadmap.created_at).where(
                LearningRoadmap.user_id == profile.id,
                LearningRoadmap.created_at >= activity_start,
            )
        )
    ).scalars().all()

    buckets: dict[date, dict[str, int]] = {}
    prod_buckets: dict[date, dict[str, float]] = {}
    first_week = _week_start(window_start)
    for index in range(6):
        bucket_start = first_week + timedelta(days=7 * index)
        buckets[bucket_start] = {"resumes": 0, "events": 0, "roadmaps": 0}
        prod_buckets[bucket_start] = {"completed": 0.0, "minutes": 0.0}

    def add_activity(values: list[datetime | None], key: str) -> None:
        for value in values:
            utc_value = _to_utc(value)
            if not utc_value:
                continue
            bucket = _week_start(utc_value.date())
            if bucket in buckets:
                buckets[bucket][key] += 1

    add_activity(list(activity_resumes), "resumes")
    add_activity(list(activity_events), "events")
    add_activity(list(activity_roadmaps) + list(activity_planner_roadmaps), "roadmaps")

    completed_calendar_events = (
        await session.execute(
            select(CalendarEvent.event_date).where(
                CalendarEvent.user_id == profile.id,
                CalendarEvent.completed.is_(True),
                CalendarEvent.event_date >= first_week,
            )
        )
    ).scalars().all()
    for ev_date in completed_calendar_events:
        b = _week_start(ev_date)
        if b in prod_buckets:
            prod_buckets[b]["completed"] += 1

    for study in study_sessions:
        b = _week_start(study.session_date)
        if b in prod_buckets and study.status == "completed":
            prod_buckets[b]["minutes"] += study.actual_minutes or study.planned_minutes

    for prog in progress_rows:
        if prog.status == "completed" and prog.completed_at:
            b = _week_start((_to_utc(prog.completed_at) or now).date())
            if b in prod_buckets:
                prod_buckets[b]["completed"] += 1
                prod_buckets[b]["minutes"] += float(prog.hours_spent or 0.0) * 60.0

    activity = []
    weekly_productivity = []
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
        pb = prod_buckets[bucket_start]
        hours = round(pb["minutes"] / 60.0, 1)
        done = int(pb["completed"])
        score = min(100, int(done * 15 + hours * 12))
        weekly_productivity.append(
            WeeklyProductivityPoint(
                label=bucket_start.strftime("%b %d"),
                start_date=bucket_start,
                completed_tasks=done,
                learning_hours=hours,
                productivity_score=score,
            )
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
        "active": roadmap_active,
        "target_role": roadmap_target_role,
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
    unread_notifications = await count_unread_notifications(session, profile.id)

    return DashboardSummary(
        profile_completion=completion,
        skills_tracked=len(canonical_skills),
        target_role=profile.target_role,
        resume=resume_summary,
        roadmap=roadmap_summary,
        jobs=jobs_summary,
        applications=applications_summary,
        learning=learning_summary,
        skill_completion=skill_completion_summary,
        calendar={
            "upcoming_count": upcoming_count,
            "missed_count": missed_count,
            "next_event": next_event,
            "upcoming_events": upcoming_outs,
        },
        activity=activity,
        weekly_productivity=weekly_productivity,
        ats_trend=ats_trend,
        skill_breakdown=skill_breakdown,
        unread_notifications=unread_notifications,
        recommendations=_recommendations(
            profile,
            completion,
            resume_summary,
            roadmap_summary,
            upcoming_count,
            missed_count,
            len(app_rows),
        ),
        generated_at=now,
    )
