"""In-app notification service with deduplication and calendar deadline sync."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, time, timedelta, tzinfo
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import CalendarEvent, Notification, StudySession, UserPreferences
from app.schemas.notifications import NotificationSeverity, NotificationType

logger = logging.getLogger(__name__)


def safe_zoneinfo(tz_name: str | None) -> tzinfo:
    cleaned = (tz_name or "UTC").strip() or "UTC"
    if cleaned.upper() in {"UTC", "ETC/UTC", "GMT"}:
        return UTC
    try:
        return ZoneInfo(cleaned)
    except (ZoneInfoNotFoundError, KeyError, ValueError):
        return UTC


async def get_user_timezone(session: AsyncSession, user_id: UUID) -> str:
    row = await session.get(UserPreferences, user_id)
    return row.timezone if row and row.timezone else "UTC"


async def create_notification(
    session: AsyncSession,
    *,
    user_id: UUID,
    notification_type: NotificationType,
    title: str,
    message: str,
    severity: NotificationSeverity = "info",
    action_url: str | None = None,
    dedupe_key: str | None = None,
    metadata: dict[str, Any] | None = None,
    commit: bool = False,
) -> Notification | None:
    """Create a user-scoped notification safely, skipping duplicates on ``dedupe_key``."""
    try:
        prefs = await session.get(UserPreferences, user_id)
        if prefs is not None and not prefs.in_app_notifications:
            return None

        if dedupe_key:
            existing = (
                await session.execute(
                    select(Notification.id).where(
                        Notification.user_id == user_id,
                        Notification.dedupe_key == dedupe_key,
                    )
                )
            ).scalar_one_or_none()
            if existing is not None:
                return None

        row = Notification(
            user_id=user_id,
            notification_type=notification_type,
            severity=severity,
            title=title.strip()[:160],
            message=message.strip()[:2000],
            action_url=action_url[:255] if action_url else None,
            dedupe_key=dedupe_key[:160] if dedupe_key else None,
            metadata_json=dict(metadata or {}),
            is_read=False,
        )
        session.add(row)
        if commit:
            await session.commit()
            await session.refresh(row)
        else:
            await session.flush()
        return row
    except IntegrityError:
        if commit:
            await session.rollback()
        return None
    except SQLAlchemyError as exc:
        logger.warning("Failed to create notification for user %s: %s", user_id, exc)
        if commit:
            await session.rollback()
        return None


async def sync_calendar_and_deadline_notifications(
    session: AsyncSession,
    *,
    user_id: UUID,
) -> int:
    """Synchronize upcoming task reminders and missed deadlines into notifications.

    Also transitions past-due incomplete calendar events & study sessions to ``missed``.
    """
    tz_name = await get_user_timezone(session, user_id)
    tz = safe_zoneinfo(tz_name)
    now_local = datetime.now(tz)
    today_local = now_local.date()
    horizon_date = today_local + timedelta(days=2)

    created = 0
    changed_rows = False

    events = (
        await session.execute(
            select(CalendarEvent).where(
                CalendarEvent.user_id == user_id,
                CalendarEvent.completed.is_(False),
                CalendarEvent.event_date <= horizon_date,
                CalendarEvent.event_date >= today_local - timedelta(days=30),
            )
        )
    ).scalars().all()

    for event in events:
        event_tz = safe_zoneinfo(event.timezone or tz_name)
        end_t = event.end_time or (
            (datetime.combine(event.event_date, event.start_time) + timedelta(hours=1)).time()
            if event.start_time
            else time(23, 59)
        )
        start_t = event.start_time or time(9, 0)
        starts_at = datetime.combine(event.event_date, start_t, tzinfo=event_tz)
        ends_at = datetime.combine(event.event_date, end_t, tzinfo=event_tz)
        now_event_tz = datetime.now(event_tz)

        # Past-due incomplete task -> mark missed & emit notification
        if ends_at < now_event_tz - timedelta(minutes=15) and event.status != "missed":
            event.status = "missed"
            changed_rows = True
            note = await create_notification(
                session,
                user_id=user_id,
                notification_type="missed_deadline",
                severity="warning",
                title=f"Missed: {event.title}"[:160],
                message=(
                    f"Scheduled for {event.event_date.isoformat()} "
                    f"({event.event_type}). Use Recover Missed Tasks to reschedule it."
                ),
                action_url="/app/calendar",
                dedupe_key=f"missed_event:{event.id}:{event.event_date.isoformat()}",
                metadata={"event_id": str(event.id), "event_type": event.event_type},
            )
            if note is not None:
                created += 1
        elif starts_at >= now_event_tz - timedelta(minutes=15):
            # Upcoming task within reminder window (or next 24h if reminder set / interview)
            remind_window = (
                timedelta(minutes=event.reminder_minutes)
                if event.reminder_minutes is not None
                else timedelta(hours=24)
                if event.event_type in {"interview", "application"}
                else None
            )
            if remind_window is not None and starts_at - now_event_tz <= remind_window:
                time_label = start_t.strftime("%H:%M") if event.start_time else "All day"
                note = await create_notification(
                    session,
                    user_id=user_id,
                    notification_type="upcoming_task",
                    severity="info",
                    title=f"Upcoming: {event.title}"[:160],
                    message=(
                        f"{event.event_date.isoformat()} at {time_label} "
                        f"({event.event_type})."
                    ),
                    action_url="/app/calendar",
                    dedupe_key=f"upcoming_event:{event.id}:{event.event_date.isoformat()}",
                    metadata={"event_id": str(event.id), "event_type": event.event_type},
                )
                if note is not None:
                    created += 1

    # Sync past-due scheduled study sessions to missed
    sessions = (
        await session.execute(
            select(StudySession).where(
                StudySession.user_id == user_id,
                StudySession.status == "scheduled",
                StudySession.session_date <= today_local,
                StudySession.session_date >= today_local - timedelta(days=30),
            )
        )
    ).scalars().all()
    for study in sessions:
        study_tz = safe_zoneinfo(study.timezone or tz_name)
        ends_at = datetime.combine(study.session_date, study.end_time, tzinfo=study_tz)
        if ends_at < datetime.now(study_tz) - timedelta(minutes=15):
            study.status = "missed"
            changed_rows = True

    if created or changed_rows:
        try:
            await session.commit()
        except SQLAlchemyError as exc:
            await session.rollback()
            logger.warning("Failed committing notification sync: %s", exc)
            return 0
    return created


async def count_unread_notifications(session: AsyncSession, user_id: UUID) -> int:
    return int(
        (
            await session.execute(
                select(func.count())
                .select_from(Notification)
                .where(Notification.user_id == user_id, Notification.is_read.is_(False))
            )
        ).scalar_one()
        or 0
    )


async def list_notifications(
    session: AsyncSession,
    *,
    user_id: UUID,
    unread_only: bool = False,
    notification_type: str | None = None,
    limit: int = 50,
    sync_first: bool = True,
) -> tuple[list[Notification], int, int]:
    if sync_first:
        await sync_calendar_and_deadline_notifications(session, user_id=user_id)

    stmt = select(Notification).where(Notification.user_id == user_id)
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    if notification_type:
        stmt = stmt.where(Notification.notification_type == notification_type)
    stmt = stmt.order_by(Notification.created_at.desc()).limit(limit)

    rows = list((await session.execute(stmt)).scalars().all())
    unread_count = await count_unread_notifications(session, user_id)
    total = int(
        (
            await session.execute(
                select(func.count())
                .select_from(Notification)
                .where(Notification.user_id == user_id)
            )
        ).scalar_one()
        or 0
    )
    return rows, total, unread_count


async def mark_notification_read(
    session: AsyncSession,
    *,
    user_id: UUID,
    notification_id: UUID,
    is_read: bool = True,
) -> Notification | None:
    row = (
        await session.execute(
            select(Notification).where(
                Notification.id == notification_id,
                Notification.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        return None
    row.is_read = is_read
    row.read_at = datetime.now(UTC) if is_read else None
    await session.commit()
    await session.refresh(row)
    return row


async def mark_all_notifications_read(session: AsyncSession, *, user_id: UUID) -> int:
    now = datetime.now(UTC)
    result = await session.execute(
        update(Notification)
        .where(Notification.user_id == user_id, Notification.is_read.is_(False))
        .values(is_read=True, read_at=now)
    )
    await session.commit()
    return int(result.rowcount or 0)


async def delete_notification(
    session: AsyncSession,
    *,
    user_id: UUID,
    notification_id: UUID,
) -> bool:
    row = (
        await session.execute(
            select(Notification).where(
                Notification.id == notification_id,
                Notification.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        return False
    await session.delete(row)
    await session.commit()
    return True
