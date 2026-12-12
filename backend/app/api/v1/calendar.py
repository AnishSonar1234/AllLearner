"""Calendar event endpoints."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status
from fastapi.responses import Response
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.db.models import CalendarEvent
from app.schemas.calendar import (
    CalendarEventCreate,
    CalendarEventListResponse,
    CalendarEventOut,
    CalendarEventUpdate,
    CalendarReminderItem,
    CalendarReminderListResponse,
)
from app.schemas.common import MessageResponse
from app.services.profile_service import get_or_create_profile

router = APIRouter(prefix="/calendar", tags=["calendar"])


@router.get("/events", response_model=CalendarEventListResponse, summary="List calendar events")
async def list_events(
    user: CurrentUser,
    session: DbSession,
    start: date | None = Query(default=None),
    end: date | None = Query(default=None),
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
    payload: CalendarEventCreate, user: CurrentUser, session: DbSession
) -> CalendarEventOut:
    await get_or_create_profile(session, user)
    event = CalendarEvent(user_id=user.id, **payload.model_dump())
    session.add(event)
    await session.commit()
    await session.refresh(event)
    return CalendarEventOut.model_validate(event)


@router.patch(
    "/events/{event_id}", response_model=CalendarEventOut, summary="Update a calendar event"
)
async def update_event(
    event_id: UUID, payload: CalendarEventUpdate, user: CurrentUser, session: DbSession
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

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(event, field, value)

    if event.start_time and event.end_time and event.end_time < event.start_time:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="end_time must be after start_time",
        )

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
    now = datetime.now(UTC)
    today = now.date()
    end_date = (now + timedelta(hours=horizon_hours)).date()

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
        event_time = row.start_time or time(9, 0)
        starts_at = datetime.combine(row.event_date, event_time, tzinfo=UTC)
        reminder_offset = timedelta(minutes=row.reminder_minutes or 0)
        remind_at = starts_at - reminder_offset
        minutes_until = int((starts_at - now).total_seconds() // 60)
        if minutes_until < -60:
            continue
        items.append(
            CalendarReminderItem(
                event=CalendarEventOut.model_validate(row),
                starts_at=starts_at,
                remind_at=remind_at,
                due=now >= remind_at,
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
