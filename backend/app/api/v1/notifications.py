"""In-app notification endpoints (strictly user-scoped)."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import CurrentUser, DbSession
from app.schemas.common import MessageResponse
from app.schemas.notifications import (
    NotificationListResponse,
    NotificationOut,
    NotificationSyncResponse,
)
from app.services.notification_service import (
    count_unread_notifications,
    delete_notification,
    list_notifications,
    mark_all_notifications_read,
    mark_notification_read,
    sync_calendar_and_deadline_notifications,
)

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=NotificationListResponse, summary="List user notifications")
async def get_notifications(
    user: CurrentUser,
    session: DbSession,
    unread_only: bool = Query(default=False),
    notification_type: str | None = Query(default=None, max_length=32),
    limit: int = Query(default=50, ge=1, le=100),
    sync: bool = Query(default=True),
) -> NotificationListResponse:
    rows, total, unread_count = await list_notifications(
        session,
        user_id=user.id,
        unread_only=unread_only,
        notification_type=notification_type,
        limit=limit,
        sync_first=sync,
    )
    return NotificationListResponse(
        items=[NotificationOut.model_validate(row) for row in rows],
        total=total,
        unread_count=unread_count,
    )


@router.post(
    "/sync",
    response_model=NotificationSyncResponse,
    summary="Sync upcoming task and missed deadline notifications",
)
async def sync_notifications(
    user: CurrentUser,
    session: DbSession,
) -> NotificationSyncResponse:
    created = await sync_calendar_and_deadline_notifications(session, user_id=user.id)
    unread_count = await count_unread_notifications(session, user.id)
    return NotificationSyncResponse(created=created, unread_count=unread_count)


@router.post(
    "/read-all",
    response_model=MessageResponse,
    summary="Mark all notifications as read",
)
async def read_all_notifications(
    user: CurrentUser,
    session: DbSession,
) -> MessageResponse:
    updated = await mark_all_notifications_read(session, user_id=user.id)
    return MessageResponse(message=f"Marked {updated} notification(s) as read")


@router.patch(
    "/{notification_id}/read",
    response_model=NotificationOut,
    summary="Mark a notification as read or unread",
)
async def patch_notification_read(
    notification_id: UUID,
    user: CurrentUser,
    session: DbSession,
    is_read: bool = Query(default=True),
) -> NotificationOut:
    row = await mark_notification_read(
        session,
        user_id=user.id,
        notification_id=notification_id,
        is_read=is_read,
    )
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found"
        )
    return NotificationOut.model_validate(row)


@router.delete(
    "/{notification_id}",
    response_model=MessageResponse,
    summary="Delete a notification",
)
async def remove_notification(
    notification_id: UUID,
    user: CurrentUser,
    session: DbSession,
) -> MessageResponse:
    deleted = await delete_notification(
        session, user_id=user.id, notification_id=notification_id
    )
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found"
        )
    return MessageResponse(message="Notification deleted")
