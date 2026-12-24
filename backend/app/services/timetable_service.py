"""AI Timetable Generator, deterministic conflict validator, and study session service."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.models import (
    Application,
    CalendarEvent,
    Job,
    LearningRoadmap,
    Roadmap,
    RoadmapModule,
    SkillAssessment,
    StudySession,
    UserPreferences,
)
from app.schemas.calendar import (
    CalendarEventOut,
    GroqTimetablePayload,
    RecoverMissedRequest,
    RecoverMissedResponse,
    StudySessionCreate,
    StudySessionOut,
    StudySessionUpdate,
    TimetableConflictNote,
    TimetableGenerateRequest,
    TimetableGenerateResponse,
    UserPreferencesUpdate,
)
from app.services.groq_service import GroqService, GroqServiceError
from app.services.notification_service import create_notification, safe_zoneinfo

logger = logging.getLogger(__name__)

WEEKDAY_CODES = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
PRIORITY_ORDER = {"high": 0, "medium": 1, "low": 2}


@dataclass(slots=True)
class CandidateTask:
    task_id: str
    title: str
    skill: str
    duration_minutes: int
    priority: str
    roadmap_id: UUID | None = None
    module_id: UUID | None = None
    topic_key: str | None = None
    description: str = ""
    event_type: str = "learning"


def _time_to_minutes(value: time) -> int:
    return value.hour * 60 + value.minute


def _minutes_to_time(total: int) -> time:
    clamped = max(0, min(23 * 60 + 59, total))
    return time(clamped // 60, clamped % 60)


def intervals_overlap(a_start: int, a_end: int, b_start: int, b_end: int) -> bool:
    """Strict half-open overlap check ``[a_start, a_end) ∩ [b_start, b_end) != ∅``."""
    return a_start < b_end and b_start < a_end


async def get_or_create_preferences(session: AsyncSession, user_id: UUID) -> UserPreferences:
    prefs = await session.get(UserPreferences, user_id)
    if prefs is None:
        prefs = UserPreferences(
            user_id=user_id,
            timezone="UTC",
            daily_study_hours=2.0,
            weekly_study_hours=10,
            preferred_study_days=["mon", "tue", "wed", "thu", "fri", "sat"],
            preferred_start_time=time(18, 0),
            preferred_end_time=time(21, 0),
            session_duration_minutes=60,
            break_duration_minutes=15,
            default_reminder_minutes=30,
            email_notifications=True,
            in_app_notifications=True,
        )
        session.add(prefs)
        await session.commit()
        await session.refresh(prefs)
    return prefs


async def update_preferences(
    session: AsyncSession, user_id: UUID, payload: UserPreferencesUpdate
) -> UserPreferences:
    prefs = await get_or_create_preferences(session, user_id)
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(prefs, field, value)
    if prefs.preferred_end_time <= prefs.preferred_start_time:
        raise ValueError("preferred_end_time must be after preferred_start_time")
    await session.commit()
    await session.refresh(prefs)
    return prefs


async def find_event_conflicts(
    session: AsyncSession,
    *,
    user_id: UUID,
    event_date: date,
    start_time: time | None,
    end_time: time | None,
    exclude_event_id: UUID | None = None,
) -> list[CalendarEvent]:
    """Return existing non-cancelled events overlapping the requested slot on ``event_date``."""
    if start_time is None:
        return []
    req_start = _time_to_minutes(start_time)
    req_end = _time_to_minutes(end_time) if end_time else min(23 * 60 + 59, req_start + 60)

    stmt = select(CalendarEvent).where(
        CalendarEvent.user_id == user_id,
        CalendarEvent.event_date == event_date,
        CalendarEvent.status != "missed",
    )
    if exclude_event_id is not None:
        stmt = stmt.where(CalendarEvent.id != exclude_event_id)

    rows = (await session.execute(stmt)).scalars().all()
    conflicts: list[CalendarEvent] = []
    for row in rows:
        if row.start_time is None:
            continue
        row_start = _time_to_minutes(row.start_time)
        row_end = _time_to_minutes(row.end_time) if row.end_time else min(23 * 60 + 59, row_start + 60)
        if intervals_overlap(req_start, req_end, row_start, row_end):
            conflicts.append(row)
    return conflicts


def _find_free_slot(
    *,
    day_busy: list[tuple[int, int]],
    window_start: int,
    window_end: int,
    duration_minutes: int,
    break_minutes: int,
    earliest_minute: int = 0,
    max_daily_minutes: int = 480,
    scheduled_today_minutes: int = 0,
) -> tuple[int, int] | None:
    """Deterministically find the earliest non-overlapping slot inside the user's window."""
    if scheduled_today_minutes + duration_minutes > max_daily_minutes:
        return None
    cursor = max(window_start, earliest_minute)
    # Round cursor up to nearest 15-minute boundary for clean calendar blocks.
    if cursor % 15 != 0:
        cursor = cursor + (15 - cursor % 15)

    sorted_busy = sorted(day_busy, key=lambda pair: (pair[0], pair[1]))
    while cursor + duration_minutes <= window_end:
        candidate_end = cursor + duration_minutes
        blocker = next(
            (pair for pair in sorted_busy if intervals_overlap(cursor, candidate_end, pair[0], pair[1])),
            None,
        )
        if blocker is None:
            return cursor, candidate_end
        cursor = blocker[1] + break_minutes
        if cursor % 15 != 0:
            cursor = cursor + (15 - cursor % 15)
    return None


async def _collect_candidate_tasks(
    session: AsyncSession,
    *,
    user_id: UUID,
    roadmap_id: UUID | None,
    default_duration: int,
    max_tasks: int,
) -> tuple[list[CandidateTask], UUID | None, str]:
    """Pull incomplete learning tasks from Week 5 ``LearningRoadmap`` (or fallback legacy ``Roadmap``)."""
    # Skill proficiency lookup so missing/beginner skills get higher priority
    assessments = (
        await session.execute(
            select(SkillAssessment).where(SkillAssessment.user_id == user_id)
        )
    ).scalars().all()
    prof_by_skill = {row.skill.lower(): row.proficiency for row in assessments}

    def _effective_priority(base_priority: str, skill: str) -> str:
        prof = prof_by_skill.get(skill.lower())
        if prof == "missing":
            return "high"
        if prof == "beginner" and base_priority != "high":
            return "medium"
        return base_priority if base_priority in PRIORITY_ORDER else "medium"

    # Prefer Week 5 LearningRoadmap
    roadmap: LearningRoadmap | None = None
    if roadmap_id is not None:
        roadmap = (
            await session.execute(
                select(LearningRoadmap).where(
                    LearningRoadmap.id == roadmap_id,
                    LearningRoadmap.user_id == user_id,
                )
            )
        ).scalar_one_or_none()
    if roadmap is None:
        roadmap = (
            await session.execute(
                select(LearningRoadmap)
                .where(LearningRoadmap.user_id == user_id, LearningRoadmap.is_active.is_(True))
                .order_by(LearningRoadmap.updated_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
    if roadmap is None:
        roadmap = (
            await session.execute(
                select(LearningRoadmap)
                .where(LearningRoadmap.user_id == user_id)
                .order_by(LearningRoadmap.updated_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()

    tasks: list[CandidateTask] = []
    if roadmap is not None:
        modules = (
            await session.execute(
                select(RoadmapModule)
                .where(RoadmapModule.roadmap_id == roadmap.id, RoadmapModule.user_id == user_id)
                .order_by(RoadmapModule.order_index.asc())
            )
        ).scalars().all()
        for mod in modules:
            if mod.status == "completed":
                continue
            for idx, item in enumerate(mod.daily_tasks or []):
                if not isinstance(item, dict) or item.get("completed"):
                    continue
                title = str(item.get("title") or f"{mod.title} session {idx + 1}").strip()
                skill = str(item.get("skill") or (mod.focus_skills[0] if mod.focus_skills else "")).strip()
                raw_dur = int(item.get("duration_minutes") or default_duration)
                dur = max(30, min(180, raw_dur))
                topic_key = str(item.get("id") or f"w{mod.week_number}-t{idx + 1}")
                tasks.append(
                    CandidateTask(
                        task_id=f"{mod.id}:{topic_key}",
                        title=title[:140],
                        skill=skill[:100],
                        duration_minutes=dur,
                        priority=_effective_priority(mod.priority, skill),
                        roadmap_id=roadmap.id,
                        module_id=mod.id,
                        topic_key=topic_key,
                        description=f"Week {mod.week_number}: {mod.title}. {mod.weekly_goal}".strip()[:2000],
                    )
                )
                if len(tasks) >= max_tasks:
                    return tasks, roadmap.id, roadmap.title
        return tasks, roadmap.id, roadmap.title

    # Fallback: legacy Week 1 Roadmap table
    legacy = (
        await session.execute(
            select(Roadmap)
            .where(Roadmap.user_id == user_id)
            .order_by(Roadmap.updated_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if legacy is not None:
        for s_idx, stage in enumerate(legacy.items or []):
            if not isinstance(stage, dict):
                continue
            focus = stage.get("focus") or []
            skill = str(focus[0]) if focus else ""
            for t_idx, item in enumerate(stage.get("tasks") or []):
                if not isinstance(item, dict) or item.get("completed"):
                    continue
                title = str(item.get("title") or f"Study task {t_idx + 1}").strip()
                tasks.append(
                    CandidateTask(
                        task_id=f"legacy-{s_idx}-{t_idx}",
                        title=title[:140],
                        skill=skill[:100],
                        duration_minutes=max(30, min(180, default_duration)),
                        priority=_effective_priority("high" if s_idx == 0 else "medium", skill),
                        description=f"{stage.get('title', 'Learning stage')} ({stage.get('duration', '')})".strip(),
                    )
                )
                if len(tasks) >= max_tasks:
                    return tasks, None, legacy.target_role
        return tasks, None, legacy.target_role

    return [], None, ""


async def _suggest_plan_with_groq(
    *,
    settings: Settings,
    tasks: list[CandidateTask],
    deadlines: list[str],
    prefs: UserPreferences,
    days: int,
    roadmap_title: str,
) -> tuple[GroqTimetablePayload | None, str | None, str | None]:
    """Ask Groq for task priority/day-offset suggestions. Returns ``(payload, model, warning)``."""
    groq = GroqService(settings)
    if not groq.configured or not tasks:
        return None, None, None

    task_lines = [
        {
            "task_id": t.task_id,
            "title": t.title,
            "skill": t.skill,
            "duration_minutes": t.duration_minutes,
            "base_priority": t.priority,
        }
        for t in tasks[:30]
    ]
    prompt = (
        "You are a study schedule planner. Suggest task priorities and optimal day offsets "
        "(0 = start date) to help a learner complete their highest-impact roadmap tasks before "
        "upcoming deadlines. Never invent new task_ids. Return ONLY valid JSON matching:\n"
        '{"strategy_summary": "...", "suggestions": [{"task_id": "...", '
        '"priority": "high|medium|low", "rationale": "...", "suggested_day_offset": 0}]}\n\n'
        f"Roadmap: {roadmap_title or 'Career Study Plan'}\n"
        f"Horizon days: {days}\n"
        f"Daily study hours: {prefs.daily_study_hours}\n"
        f"Preferred study days: {', '.join(prefs.preferred_study_days or WEEKDAY_CODES)}\n"
        f"Upcoming deadlines/interviews: {deadlines or ['None']}\n"
        f"Candidate tasks: {task_lines}"
    )

    try:
        result = await groq.structured_completion_with_usage(
            [
                {
                    "role": "system",
                    "content": "Respond strictly with valid JSON matching the requested schema.",
                },
                {"role": "user", "content": prompt},
            ],
            GroqTimetablePayload,
            temperature=0.2,
            max_tokens=900,
        )
        return result.data, result.model, None
    except GroqServiceError as exc:
        logger.warning("Groq timetable suggestion failed, using deterministic fallback: %s", exc)
        return None, None, f"AI scheduling unavailable ({exc.__class__.__name__}); used deterministic planner."


async def generate_ai_timetable(
    session: AsyncSession,
    *,
    user_id: UUID,
    payload: TimetableGenerateRequest,
    settings: Settings,
) -> TimetableGenerateResponse:
    """Generate a conflict-free study timetable from roadmap + preferences + existing events."""
    prefs = await get_or_create_preferences(session, user_id)
    tz = safe_zoneinfo(prefs.timezone)
    now_local = datetime.now(tz)
    start_day = payload.start_date or now_local.date()
    end_day = start_day + timedelta(days=payload.days - 1)

    warnings: list[str] = []

    # When regenerating, clear only unlocked future AI-generated entries in the horizon.
    if payload.regenerate:
        stale_events = (
            await session.execute(
                select(CalendarEvent).where(
                    CalendarEvent.user_id == user_id,
                    CalendarEvent.source == "ai_timetable",
                    CalendarEvent.is_locked.is_(False),
                    CalendarEvent.completed.is_(False),
                    CalendarEvent.event_date >= start_day,
                    CalendarEvent.event_date <= end_day,
                )
            )
        ).scalars().all()
        stale_ids = [ev.id for ev in stale_events]
        if stale_ids:
            await session.execute(
                delete(StudySession).where(
                    StudySession.user_id == user_id,
                    StudySession.calendar_event_id.in_(stale_ids),
                    StudySession.status.in_(["scheduled", "rescheduled"]),
                )
            )
            await session.execute(
                delete(CalendarEvent).where(
                    CalendarEvent.user_id == user_id,
                    CalendarEvent.id.in_(stale_ids),
                )
            )
            await session.flush()

    # Load existing calendar commitments in the horizon so we preserve them deterministically.
    existing_events = (
        await session.execute(
            select(CalendarEvent).where(
                CalendarEvent.user_id == user_id,
                CalendarEvent.event_date >= start_day,
                CalendarEvent.event_date <= end_day,
                CalendarEvent.status != "missed",
            )
        )
    ).scalars().all()

    busy_by_day: dict[date, list[tuple[int, int]]] = {}
    for ev in existing_events:
        if ev.start_time is None:
            continue
        s_min = _time_to_minutes(ev.start_time)
        e_min = _time_to_minutes(ev.end_time) if ev.end_time else min(23 * 60 + 59, s_min + 60)
        busy_by_day.setdefault(ev.event_date, []).append((s_min, e_min))

    preserved_count = len(existing_events)

    # Upcoming interview / application deadlines for AI context
    app_rows = (
        await session.execute(
            select(Application, Job)
            .join(Job, Job.id == Application.job_id)
            .where(
                Application.user_id == user_id,
                Application.interview_date.is_not(None),
            )
        )
    ).all()
    deadlines = [
        f"Interview: {job.title} at {job.company} on {app.interview_date.date().isoformat()}"
        for app, job in app_rows
        if app.interview_date and start_day <= app.interview_date.date() <= end_day + timedelta(days=14)
    ]
    for ev in existing_events:
        if ev.event_type in {"interview", "application"}:
            deadlines.append(f"{ev.event_type.title()}: {ev.title} on {ev.event_date.isoformat()}")

    candidate_tasks, resolved_roadmap_id, roadmap_title = await _collect_candidate_tasks(
        session,
        user_id=user_id,
        roadmap_id=payload.roadmap_id,
        default_duration=prefs.session_duration_minutes,
        max_tasks=payload.max_sessions,
    )

    if not candidate_tasks:
        warnings.append(
            "No incomplete learning roadmap tasks found. Generate a roadmap on the Roadmap page to populate your timetable."
        )
        return TimetableGenerateResponse(
            mode="deterministic",
            model=None,
            strategy_summary="No pending roadmap tasks to schedule.",
            timezone=prefs.timezone,
            start_date=start_day,
            end_date=end_day,
            created_events=[],
            created_sessions=[],
            skipped_tasks=[],
            preserved_existing_count=preserved_count,
            total_scheduled_minutes=0,
            roadmap_id=resolved_roadmap_id,
            roadmap_title=roadmap_title,
            warnings=warnings,
        )

    ai_payload: GroqTimetablePayload | None = None
    ai_model: str | None = None
    if payload.include_ai:
        ai_payload, ai_model, ai_warn = await _suggest_plan_with_groq(
            settings=settings,
            tasks=candidate_tasks,
            deadlines=deadlines,
            prefs=prefs,
            days=payload.days,
            roadmap_title=roadmap_title,
        )
        if ai_warn:
            warnings.append(ai_warn)

    # Apply validated AI suggestions ONLY to real existing task_ids.
    suggestion_map = (
        {s.task_id: s for s in ai_payload.suggestions}
        if ai_payload is not None
        else {}
    )
    ordered_tasks = sorted(
        candidate_tasks,
        key=lambda t: (
            suggestion_map[t.task_id].suggested_day_offset
            if t.task_id in suggestion_map and suggestion_map[t.task_id].suggested_day_offset is not None
            else 999,
            PRIORITY_ORDER.get(
                suggestion_map[t.task_id].priority if t.task_id in suggestion_map else t.priority,
                1,
            ),
        ),
    )

    allowed_days = set(prefs.preferred_study_days or WEEKDAY_CODES)
    study_dates = [
        start_day + timedelta(days=offset)
        for offset in range(payload.days)
        if WEEKDAY_CODES[(start_day + timedelta(days=offset)).weekday()] in allowed_days
    ]
    if not study_dates:
        study_dates = [start_day + timedelta(days=offset) for offset in range(payload.days)]
        warnings.append("Preferred study days matched no days in the selected range; expanded to all days.")

    window_start = _time_to_minutes(prefs.preferred_start_time)
    window_end = _time_to_minutes(prefs.preferred_end_time)
    max_daily_minutes = max(30, int(round(prefs.daily_study_hours * 60)))
    max_weekly_minutes = max(60, int(prefs.weekly_study_hours * 60))
    break_minutes = max(0, int(prefs.break_duration_minutes))

    scheduled_minutes_by_day: dict[date, int] = {}
    scheduled_minutes_by_week: dict[date, int] = {}
    created_events: list[CalendarEvent] = []
    created_sessions: list[StudySession] = []
    skipped_tasks: list[TimetableConflictNote] = []

    for task in ordered_tasks:
        suggestion = suggestion_map.get(task.task_id)
        final_priority = suggestion.priority if suggestion else task.priority
        preferred_day = (
            start_day + timedelta(days=suggestion.suggested_day_offset)
            if suggestion and suggestion.suggested_day_offset is not None
            else None
        )

        # Build candidate day ordering: suggested day first (if valid), then chronological
        ordered_days = list(study_dates)
        if preferred_day in ordered_days:
            ordered_days.remove(preferred_day)
            ordered_days.insert(0, preferred_day)

        placed = False
        for day in ordered_days:
            week_key = day - timedelta(days=day.weekday())
            if scheduled_minutes_by_week.get(week_key, 0) + task.duration_minutes > max_weekly_minutes:
                continue

            earliest = 0
            if day == now_local.date():
                earliest = now_local.hour * 60 + now_local.minute + 15

            slot = _find_free_slot(
                day_busy=busy_by_day.get(day, []) if payload.preserve_existing else [],
                window_start=window_start,
                window_end=window_end,
                duration_minutes=task.duration_minutes,
                break_minutes=break_minutes,
                earliest_minute=earliest,
                max_daily_minutes=max_daily_minutes,
                scheduled_today_minutes=scheduled_minutes_by_day.get(day, 0),
            )
            if slot is None:
                continue

            s_min, e_min = slot
            s_time = _minutes_to_time(s_min)
            e_time = _minutes_to_time(e_min)
            note_desc = task.description
            if suggestion and suggestion.rationale:
                note_desc = f"{note_desc}\n\nAI priority note: {suggestion.rationale}".strip()[:2000]

            event = CalendarEvent(
                user_id=user_id,
                title=task.title,
                description=note_desc,
                event_date=day,
                start_time=s_time,
                end_time=e_time,
                event_type=task.event_type,
                reminder_minutes=prefs.default_reminder_minutes,
                completed=False,
                priority=final_priority,
                source="ai_timetable",
                roadmap_id=task.roadmap_id,
                module_id=task.module_id,
                skill=task.skill,
                timezone=prefs.timezone,
                is_locked=False,
                status="scheduled",
            )
            session.add(event)
            await session.flush()

            study = StudySession(
                user_id=user_id,
                calendar_event_id=event.id,
                roadmap_id=task.roadmap_id,
                module_id=task.module_id,
                topic_key=task.topic_key,
                title=task.title,
                skill=task.skill,
                priority=final_priority,
                session_date=day,
                start_time=s_time,
                end_time=e_time,
                timezone=prefs.timezone,
                planned_minutes=task.duration_minutes,
                actual_minutes=0,
                status="scheduled",
                source="ai_timetable",
                notes=note_desc,
            )
            session.add(study)
            await session.flush()

            busy_by_day.setdefault(day, []).append((s_min, e_min))
            scheduled_minutes_by_day[day] = scheduled_minutes_by_day.get(day, 0) + task.duration_minutes
            scheduled_minutes_by_week[week_key] = (
                scheduled_minutes_by_week.get(week_key, 0) + task.duration_minutes
            )
            created_events.append(event)
            created_sessions.append(study)
            placed = True
            break

        if not placed:
            skipped_tasks.append(
                TimetableConflictNote(
                    task_title=task.title,
                    reason=(
                        f"Could not fit {task.duration_minutes}m without overlapping existing "
                        f"events or exceeding daily/weekly study limits."
                    ),
                )
            )

    if created_events:
        await create_notification(
            session,
            user_id=user_id,
            notification_type="learning_milestone",
            severity="success",
            title=f"Scheduled {len(created_events)} study session(s)",
            message=(
                f"Your {'AI-assisted' if ai_payload else 'conflict-free'} timetable covers "
                f"{start_day.isoformat()} to {end_day.isoformat()} ({prefs.timezone})."
            ),
            action_url="/app/calendar",
            dedupe_key=None,
            metadata={"count": len(created_events)},
        )

    await session.commit()
    for ev in created_events:
        await session.refresh(ev)
    for st in created_sessions:
        await session.refresh(st)

    total_minutes = sum(st.planned_minutes for st in created_sessions)
    mode = "ai" if ai_payload is not None else "deterministic"
    summary = (
        ai_payload.strategy_summary
        if ai_payload and ai_payload.strategy_summary
        else (
            f"Deterministically scheduled {len(created_events)} non-overlapping session(s) "
            f"({round(total_minutes / 60, 1)}h) while preserving {preserved_count} existing event(s)."
        )
    )

    return TimetableGenerateResponse(
        mode=mode,
        model=ai_model,
        strategy_summary=summary,
        timezone=prefs.timezone,
        start_date=start_day,
        end_date=end_day,
        created_events=[CalendarEventOut.model_validate(ev) for ev in created_events],
        created_sessions=[StudySessionOut.model_validate(st) for st in created_sessions],
        skipped_tasks=skipped_tasks,
        preserved_existing_count=preserved_count,
        total_scheduled_minutes=total_minutes,
        roadmap_id=resolved_roadmap_id,
        roadmap_title=roadmap_title,
        warnings=warnings,
    )


async def recover_missed_tasks(
    session: AsyncSession,
    *,
    user_id: UUID,
    payload: RecoverMissedRequest,
) -> RecoverMissedResponse:
    """Reschedule missed/overdue incomplete events into the next available conflict-free slots."""
    prefs = await get_or_create_preferences(session, user_id)
    tz = safe_zoneinfo(prefs.timezone)
    now_local = datetime.now(tz)
    start_day = payload.start_date or now_local.date()
    end_day = start_day + timedelta(days=payload.days - 1)

    missed_events = (
        await session.execute(
            select(CalendarEvent)
            .where(
                CalendarEvent.user_id == user_id,
                CalendarEvent.completed.is_(False),
                CalendarEvent.is_locked.is_(False),
                (CalendarEvent.status == "missed") | (CalendarEvent.event_date < now_local.date()),
            )
            .order_by(CalendarEvent.event_date.asc(), CalendarEvent.start_time.asc())
            .limit(20)
        )
    ).scalars().all()

    if not missed_events:
        return RecoverMissedResponse(
            recovered_events=[],
            unscheduled=[],
            timezone=prefs.timezone,
            message="No missed tasks found to recover.",
        )

    existing_events = (
        await session.execute(
            select(CalendarEvent).where(
                CalendarEvent.user_id == user_id,
                CalendarEvent.event_date >= start_day,
                CalendarEvent.event_date <= end_day,
                CalendarEvent.status != "missed",
            )
        )
    ).scalars().all()
    busy_by_day: dict[date, list[tuple[int, int]]] = {}
    for ev in existing_events:
        if ev.start_time is None:
            continue
        s_min = _time_to_minutes(ev.start_time)
        e_min = _time_to_minutes(ev.end_time) if ev.end_time else min(23 * 60 + 59, s_min + 60)
        busy_by_day.setdefault(ev.event_date, []).append((s_min, e_min))

    allowed_days = set(prefs.preferred_study_days or WEEKDAY_CODES)
    candidate_days = [
        start_day + timedelta(days=offset)
        for offset in range(payload.days)
        if WEEKDAY_CODES[(start_day + timedelta(days=offset)).weekday()] in allowed_days
    ] or [start_day + timedelta(days=offset) for offset in range(payload.days)]

    window_start = _time_to_minutes(prefs.preferred_start_time)
    window_end = _time_to_minutes(prefs.preferred_end_time)
    max_daily_minutes = max(30, int(round(prefs.daily_study_hours * 60)))
    scheduled_today: dict[date, int] = {}

    recovered: list[CalendarEvent] = []
    unscheduled: list[TimetableConflictNote] = []

    for ev in missed_events:
        duration = prefs.session_duration_minutes
        if ev.start_time and ev.end_time:
            diff = _time_to_minutes(ev.end_time) - _time_to_minutes(ev.start_time)
            if 15 <= diff <= 240:
                duration = diff

        placed = False
        for day in candidate_days:
            earliest = now_local.hour * 60 + now_local.minute + 15 if day == now_local.date() else 0
            slot = _find_free_slot(
                day_busy=busy_by_day.get(day, []),
                window_start=window_start,
                window_end=window_end,
                duration_minutes=duration,
                break_minutes=prefs.break_duration_minutes,
                earliest_minute=earliest,
                max_daily_minutes=max_daily_minutes,
                scheduled_today_minutes=scheduled_today.get(day, 0),
            )
            if slot is None:
                continue
            s_min, e_min = slot
            ev.event_date = day
            ev.start_time = _minutes_to_time(s_min)
            ev.end_time = _minutes_to_time(e_min)
            ev.status = "rescheduled"
            busy_by_day.setdefault(day, []).append((s_min, e_min))
            scheduled_today[day] = scheduled_today.get(day, 0) + duration

            # Sync linked study session if any
            linked_session = (
                await session.execute(
                    select(StudySession).where(
                        StudySession.calendar_event_id == ev.id,
                        StudySession.user_id == user_id,
                    )
                )
            ).scalar_one_or_none()
            if linked_session is not None:
                linked_session.session_date = day
                linked_session.start_time = ev.start_time
                linked_session.end_time = ev.end_time
                linked_session.status = "rescheduled"

            recovered.append(ev)
            placed = True
            break

        if not placed:
            unscheduled.append(
                TimetableConflictNote(
                    task_title=ev.title,
                    reason="No conflict-free slot available within the recovery window.",
                )
            )

    await session.commit()
    for ev in recovered:
        await session.refresh(ev)

    return RecoverMissedResponse(
        recovered_events=[CalendarEventOut.model_validate(ev) for ev in recovered],
        unscheduled=unscheduled,
        timezone=prefs.timezone,
        message=(
            f"Recovered {len(recovered)} missed task(s)."
            if recovered
            else "Could not find free slots to recover missed tasks."
        ),
    )


async def list_study_sessions(
    session: AsyncSession,
    *,
    user_id: UUID,
    start: date | None = None,
    end: date | None = None,
    status_filter: str | None = None,
) -> tuple[list[StudySession], int, int]:
    stmt = select(StudySession).where(StudySession.user_id == user_id)
    if start:
        stmt = stmt.where(StudySession.session_date >= start)
    if end:
        stmt = stmt.where(StudySession.session_date <= end)
    if status_filter:
        stmt = stmt.where(StudySession.status == status_filter)
    stmt = stmt.order_by(StudySession.session_date.asc(), StudySession.start_time.asc())
    rows = list((await session.execute(stmt)).scalars().all())
    planned = sum(r.planned_minutes for r in rows)
    actual = sum(r.actual_minutes for r in rows)
    return rows, planned, actual


async def create_study_session(
    session: AsyncSession,
    *,
    user_id: UUID,
    payload: StudySessionCreate,
) -> StudySession:
    conflicts = await find_event_conflicts(
        session,
        user_id=user_id,
        event_date=payload.session_date,
        start_time=payload.start_time,
        end_time=payload.end_time,
    )
    if conflicts:
        raise ValueError(
            f"Time slot overlaps with existing event '{conflicts[0].title}'."
        )

    planned = max(15, _time_to_minutes(payload.end_time) - _time_to_minutes(payload.start_time))
    event = CalendarEvent(
        user_id=user_id,
        title=payload.title[:140],
        description=payload.notes,
        event_date=payload.session_date,
        start_time=payload.start_time,
        end_time=payload.end_time,
        event_type="learning",
        reminder_minutes=30,
        priority=payload.priority,
        source="manual",
        roadmap_id=payload.roadmap_id,
        module_id=payload.module_id,
        skill=payload.skill,
        timezone=payload.timezone,
        status="scheduled",
    )
    session.add(event)
    await session.flush()

    study = StudySession(
        user_id=user_id,
        calendar_event_id=event.id,
        roadmap_id=payload.roadmap_id,
        module_id=payload.module_id,
        topic_key=payload.topic_key,
        title=payload.title,
        skill=payload.skill,
        priority=payload.priority,
        session_date=payload.session_date,
        start_time=payload.start_time,
        end_time=payload.end_time,
        timezone=payload.timezone,
        planned_minutes=planned,
        actual_minutes=0,
        status="scheduled",
        source="manual",
        notes=payload.notes,
    )
    session.add(study)
    await session.commit()
    await session.refresh(study)
    return study


async def update_study_session(
    session: AsyncSession,
    *,
    user_id: UUID,
    session_id: UUID,
    payload: StudySessionUpdate,
) -> StudySession | None:
    study = (
        await session.execute(
            select(StudySession).where(
                StudySession.id == session_id,
                StudySession.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if study is None:
        return None

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(study, field, value)

    if study.end_time <= study.start_time:
        raise ValueError("end_time must be after start_time")

    study.planned_minutes = max(
        15, _time_to_minutes(study.end_time) - _time_to_minutes(study.start_time)
    )
    if study.status == "completed":
        study.completed_at = study.completed_at or datetime.now(UTC)
        if study.actual_minutes == 0:
            study.actual_minutes = study.planned_minutes
    elif study.status in {"scheduled", "rescheduled"}:
        study.completed_at = None

    # Keep linked calendar event synchronized
    if study.calendar_event_id:
        ev = (
            await session.execute(
                select(CalendarEvent).where(
                    CalendarEvent.id == study.calendar_event_id,
                    CalendarEvent.user_id == user_id,
                )
            )
        ).scalar_one_or_none()
        if ev is not None:
            ev.event_date = study.session_date
            ev.start_time = study.start_time
            ev.end_time = study.end_time
            ev.title = study.title[:140]
            ev.priority = study.priority
            ev.completed = study.status == "completed"
            ev.status = "completed" if ev.completed else (
                study.status if study.status in {"scheduled", "missed", "rescheduled"} else "scheduled"
            )

    await session.commit()
    await session.refresh(study)
    return study
