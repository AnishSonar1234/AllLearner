"""Calendar event endpoints."""

from __future__ import annotations

from datetime import date
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.db.models import CalendarEvent
from app.schemas.calendar import (
    CalendarEventCreate,
    CalendarEventListResponse,
    CalendarEventOut,
    CalendarEventUpdate,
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
