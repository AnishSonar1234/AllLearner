"""Calendar event, study session, preferences, and AI timetable endpoints."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status
from fastapi.responses import Response
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.core.config import get_settings
from app.db.models import CalendarEvent, StudySession
from app.schemas.calendar import (
    CalendarEventCreate,
    CalendarEventListResponse,
    CalendarEventOut,
    CalendarEventUpdate,
    CalendarReminderItem,
    CalendarReminderListResponse,
    RecoverMissedRequest,
    RecoverMissedResponse,
    RescheduleEventRequest,
    StudySessionCreate,
    StudySessionListResponse,
    StudySessionOut,
    StudySessionUpdate,
    TimetableGenerateRequest,
    TimetableGenerateResponse,
    UserPreferencesOut,
    UserPreferencesUpdate,
)
from app.schemas.common import MessageResponse
from app.services.notification_service import get_user_timezone, safe_zoneinfo
from app.services.profile_service import get_or_create_profile
from app.services.timetable_service import (
    create_study_session,
    find_event_conflicts,
    generate_ai_timetable,
    get_or_create_preferences,
    list_study_sessions,
    recover_missed_tasks,
    update_preferences,
    update_study_session,
)

router = APIRouter(prefix="/calendar", tags=["calendar"])


@router.get("/events", response_model=CalendarEventListResponse, summary="List calendar events")
async def list_events(
    user: CurrentUser,
    session: DbSession,
    start: date | None = Query(default=None),
    end: date | None = Query(default=None),
    event_status: str | None = Query(default=None, alias="status", max_length=20),
) -> CalendarEventListResponse:
    if start and end and end < start:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="end must be on or after start",
        )

    query = select(CalendarEvent).where(CalendarEvent.user_id == user.id)
    if start:
        query = query.where(CalendarEvent.event_date >= start)
    if end:
        query = query.where(CalendarEvent.event_date <= end)
    if event_status:
        query = query.where(CalendarEvent.status == event_status)
    query = query.order_by(
        CalendarEvent.event_date.asc(),
        CalendarEvent.start_time.asc(),
        CalendarEvent.created_at.asc(),
    )

    rows = (await session.execute(query)).scalars().all()
    items = [CalendarEventOut.model_validate(row) for row in rows]
    return CalendarEventListResponse(items=items, total=len(items))


@router.post(
    "/events",
    response_model=CalendarEventOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a calendar event",
)
async def create_event(
    payload: CalendarEventCreate,
    user: CurrentUser,
    session: DbSession,
    check_conflicts: bool = Query(default=True),
) -> CalendarEventOut:
    await get_or_create_profile(session, user)
    if check_conflicts and payload.start_time is not None:
        conflicts = await find_event_conflicts(
            session,
            user_id=user.id,
            event_date=payload.event_date,
            start_time=payload.start_time,
            end_time=payload.end_time,
        )
        if conflicts:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Time slot overlaps with existing event '{conflicts[0].title}'.",
            )

    data = payload.model_dump()
    if data.get("timezone") == "UTC":
        data["timezone"] = await get_user_timezone(session, user.id)
    event = CalendarEvent(user_id=user.id, **data)
    session.add(event)
    await session.commit()
    await session.refresh(event)
    return CalendarEventOut.model_validate(event)


@router.patch(
    "/events/{event_id}", response_model=CalendarEventOut, summary="Update a calendar event"
)
async def update_event(
    event_id: UUID,
    payload: CalendarEventUpdate,
    user: CurrentUser,
    session: DbSession,
) -> CalendarEventOut:
    event = (
        await session.execute(
            select(CalendarEvent).where(
                CalendarEvent.id == event_id, CalendarEvent.user_id == user.id
            )
        )
    ).scalar_one_or_none()
    if event is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found")

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(event, field, value)

    if event.start_time and event.end_time and event.end_time < event.start_time:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="end_time must be after start_time",
        )

    if "completed" in updates and "status" not in updates:
        event.status = "completed" if event.completed else "scheduled"
    elif "status" in updates and updates["status"] == "completed":
        event.completed = True

    # Keep linked study session aligned when event is updated or completed.
    linked_session = (
        await session.execute(
            select(StudySession).where(
                StudySession.calendar_event_id == event.id,
                StudySession.user_id == user.id,
            )
        )
    ).scalar_one_or_none()
    if linked_session is not None:
        linked_session.title = event.title[:160]
        linked_session.session_date = event.event_date
        if event.start_time and event.end_time and event.end_time > event.start_time:
            linked_session.start_time = event.start_time
            linked_session.end_time = event.end_time
            linked_session.planned_minutes = max(
                15,
                (event.end_time.hour * 60 + event.end_time.minute)
                - (event.start_time.hour * 60 + event.start_time.minute),
            )
        if event.completed:
            linked_session.status = "completed"
            linked_session.completed_at = linked_session.completed_at or datetime.now(UTC)
            if linked_session.actual_minutes == 0:
                linked_session.actual_minutes = linked_session.planned_minutes
        elif event.status in {"scheduled", "missed", "rescheduled"}:
            linked_session.status = event.status
            linked_session.completed_at = None

    await session.commit()
    await session.refresh(event)
    return CalendarEventOut.model_validate(event)


@router.post(
    "/events/{event_id}/reschedule",
    response_model=CalendarEventOut,
    summary="Reschedule a calendar event with deterministic overlap checking",
)
async def reschedule_event(
    event_id: UUID,
    payload: RescheduleEventRequest,
    user: CurrentUser,
    session: DbSession,
) -> CalendarEventOut:
    event = (
        await session.execute(
            select(CalendarEvent).where(
                CalendarEvent.id == event_id, CalendarEvent.user_id == user.id
            )
        )
    ).scalar_one_or_none()
    if event is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found")

    next_start = payload.start_time if payload.start_time is not None else event.start_time
    next_end = payload.end_time if payload.end_time is not None else event.end_time
    if not payload.allow_overlap and next_start is not None:
        conflicts = await find_event_conflicts(
            session,
            user_id=user.id,
            event_date=payload.event_date,
            start_time=next_start,
            end_time=next_end,
            exclude_event_id=event.id,
        )
        if conflicts:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot reschedule: overlaps with '{conflicts[0].title}'.",
            )

    event.event_date = payload.event_date
    event.start_time = next_start
    event.end_time = next_end
    if not event.completed:
        event.status = "rescheduled"

    linked_session = (
        await session.execute(
            select(StudySession).where(
                StudySession.calendar_event_id == event.id,
                StudySession.user_id == user.id,
            )
        )
    ).scalar_one_or_none()
    if linked_session is not None and next_start and next_end and next_end > next_start:
        linked_session.session_date = payload.event_date
        linked_session.start_time = next_start
        linked_session.end_time = next_end
        linked_session.status = "rescheduled"

    await session.commit()
    await session.refresh(event)
    return CalendarEventOut.model_validate(event)


@router.delete(
    "/events/{event_id}", response_model=MessageResponse, summary="Delete a calendar event"
)
async def delete_event(
    event_id: UUID, user: CurrentUser, session: DbSession
) -> MessageResponse:
    event = (
        await session.execute(
            select(CalendarEvent).where(
                CalendarEvent.id == event_id, CalendarEvent.user_id == user.id
            )
        )
    ).scalar_one_or_none()
    if event is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found")
    await session.delete(event)
    await session.commit()
    return MessageResponse(message="Event deleted")


# ---------------------------------------------------------------------------
# User scheduling preferences
# ---------------------------------------------------------------------------


@router.get(
    "/preferences",
    response_model=UserPreferencesOut,
    summary="Get the user's study and calendar preferences",
)
async def read_preferences(user: CurrentUser, session: DbSession) -> UserPreferencesOut:
    await get_or_create_profile(session, user)
    prefs = await get_or_create_preferences(session, user.id)
    return UserPreferencesOut.model_validate(prefs)


@router.put(
    "/preferences",
    response_model=UserPreferencesOut,
    summary="Update the user's study and calendar preferences",
)
async def save_preferences(
    payload: UserPreferencesUpdate, user: CurrentUser, session: DbSession
) -> UserPreferencesOut:
    await get_or_create_profile(session, user)
    try:
        prefs = await update_preferences(session, user.id, payload)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc
    return UserPreferencesOut.model_validate(prefs)


# ---------------------------------------------------------------------------
# Study sessions
# ---------------------------------------------------------------------------


@router.get(
    "/sessions",
    response_model=StudySessionListResponse,
    summary="List study sessions",
)
async def get_sessions(
    user: CurrentUser,
    session: DbSession,
    start: date | None = Query(default=None),
    end: date | None = Query(default=None),
    session_status: str | None = Query(default=None, alias="status", max_length=20),
) -> StudySessionListResponse:
    rows, planned, actual = await list_study_sessions(
        session, user_id=user.id, start=start, end=end, status_filter=session_status
    )
    return StudySessionListResponse(
        items=[StudySessionOut.model_validate(row) for row in rows],
        total=len(rows),
        total_planned_minutes=planned,
        total_actual_minutes=actual,
    )


@router.post(
    "/sessions",
    response_model=StudySessionOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a study session with conflict validation",
)
async def post_session(
    payload: StudySessionCreate, user: CurrentUser, session: DbSession
) -> StudySessionOut:
    await get_or_create_profile(session, user)
    try:
        study = await create_study_session(session, user_id=user.id, payload=payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return StudySessionOut.model_validate(study)


@router.patch(
    "/sessions/{session_id}",
    response_model=StudySessionOut,
    summary="Update a study session",
)
async def patch_session(
    session_id: UUID,
    payload: StudySessionUpdate,
    user: CurrentUser,
    session: DbSession,
) -> StudySessionOut:
    try:
        study = await update_study_session(
            session, user_id=user.id, session_id=session_id, payload=payload
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc
    if study is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Study session not found")
    return StudySessionOut.model_validate(study)


# ---------------------------------------------------------------------------
# AI Timetable Generator & Missed Task Recovery
# ---------------------------------------------------------------------------


@router.post(
    "/timetable/generate",
    response_model=TimetableGenerateResponse,
    summary="Generate a conflict-free AI study timetable from roadmap & preferences",
)
async def generate_timetable(
    payload: TimetableGenerateRequest, user: CurrentUser, session: DbSession
) -> TimetableGenerateResponse:
    await get_or_create_profile(session, user)
    return await generate_ai_timetable(
        session, user_id=user.id, payload=payload, settings=get_settings()
    )


@router.post(
    "/timetable/recover-missed",
    response_model=RecoverMissedResponse,
    summary="Reschedule missed tasks into upcoming conflict-free study slots",
)
async def recover_missed(
    payload: RecoverMissedRequest, user: CurrentUser, session: DbSession
) -> RecoverMissedResponse:
    await get_or_create_profile(session, user)
    return await recover_missed_tasks(session, user_id=user.id, payload=payload)


# ---------------------------------------------------------------------------
# Reminders & ICS export
# ---------------------------------------------------------------------------


def _escape_ics_text(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
    )


@router.get(
    "/reminders",
    response_model=CalendarReminderListResponse,
    summary="Upcoming calendar reminders",
)
async def list_reminders(
    user: CurrentUser,
    session: DbSession,
    horizon_hours: int = Query(default=168, ge=1, le=720),
) -> CalendarReminderListResponse:
    tz_name = await get_user_timezone(session, user.id)
    tz = safe_zoneinfo(tz_name)
    now_local = datetime.now(tz)
    today = now_local.date()
    end_date = (now_local + timedelta(hours=horizon_hours)).date()

    rows = (
        await session.execute(
            select(CalendarEvent)
            .where(
                CalendarEvent.user_id == user.id,
                CalendarEvent.completed.is_(False),
                CalendarEvent.reminder_minutes.is_not(None),
                CalendarEvent.event_date >= today,
                CalendarEvent.event_date <= end_date,
            )
            .order_by(CalendarEvent.event_date.asc(), CalendarEvent.start_time.asc())
        )
    ).scalars().all()

    items: list[CalendarReminderItem] = []
    for row in rows:
        event_tz = safe_zoneinfo(row.timezone or tz_name)
        event_time = row.start_time or time(9, 0)
        starts_at = datetime.combine(row.event_date, event_time, tzinfo=event_tz).astimezone(UTC)
        now_utc = now_local.astimezone(UTC)
        reminder_offset = timedelta(minutes=row.reminder_minutes or 0)
        remind_at = starts_at - reminder_offset
        minutes_until = int((starts_at - now_utc).total_seconds() // 60)
        if minutes_until < -60:
            continue
        items.append(
            CalendarReminderItem(
                event=CalendarEventOut.model_validate(row),
                starts_at=starts_at,
                remind_at=remind_at,
                due=now_utc >= remind_at,
                minutes_until_start=max(0, minutes_until),
            )
        )

    return CalendarReminderListResponse(items=items, total=len(items))


@router.get("/events/export.ics", summary="Export calendar events as iCalendar (.ics)")
async def export_ics(user: CurrentUser, session: DbSession) -> Response:
    rows = (
        await session.execute(
            select(CalendarEvent)
            .where(CalendarEvent.user_id == user.id)
            .order_by(CalendarEvent.event_date.asc(), CalendarEvent.start_time.asc())
        )
    ).scalars().all()

    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//AI Career Compass//Calendar//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
    ]
    for row in rows:
        lines.append("BEGIN:VEVENT")
        lines.append(f"UID:{row.id}@aicareercompass")
        lines.append(f"DTSTAMP:{stamp}")
        if row.start_time is not None:
            start_dt = datetime.combine(row.event_date, row.start_time)
            end_dt = (
                datetime.combine(row.event_date, row.end_time)
                if row.end_time is not None
                else start_dt + timedelta(hours=1)
            )
            lines.append(f"DTSTART:{start_dt.strftime('%Y%m%dT%H%M%S')}")
            lines.append(f"DTEND:{end_dt.strftime('%Y%m%dT%H%M%S')}")
        else:
            lines.append(f"DTSTART;VALUE=DATE:{row.event_date.strftime('%Y%m%d')}")
            next_day = row.event_date + timedelta(days=1)
            lines.append(f"DTEND;VALUE=DATE:{next_day.strftime('%Y%m%d')}")

        lines.append(f"SUMMARY:{_escape_ics_text(row.title)}")
        if row.description:
            lines.append(f"DESCRIPTION:{_escape_ics_text(row.description)}")
        lines.append(f"CATEGORIES:{row.event_type.upper()}")
        if row.reminder_minutes is not None:
            lines.extend(
                [
                    "BEGIN:VALARM",
                    "ACTION:DISPLAY",
                    f"DESCRIPTION:{_escape_ics_text(row.title)}",
                    f"TRIGGER:-PT{row.reminder_minutes}M",
                    "END:VALARM",
                ]
            )
        lines.append("END:VEVENT")

    lines.append("END:VCALENDAR")
    body = "\r\n".join(lines) + "\r\n"
    return Response(
        content=body,
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="career-compass-calendar.ics"'},
    )
