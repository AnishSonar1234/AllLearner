"""In-app notification schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

NotificationType = Literal[
    "upcoming_task",
    "missed_deadline",
    "learning_milestone",
    "application_update",
    "system",
]
NotificationSeverity = Literal["info", "success", "warning", "error"]


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    notification_type: NotificationType
    severity: NotificationSeverity
    title: str
    message: str
    action_url: str | None = None
    metadata_json: dict[str, Any] = Field(default_factory=dict)
    is_read: bool
    read_at: datetime | None = None
    created_at: datetime


class NotificationListResponse(BaseModel):
    items: list[NotificationOut]
    total: int
    unread_count: int


class NotificationSyncResponse(BaseModel):
    created: int
    unread_count: int
