"""Calendar schemas."""

from __future__ import annotations

from datetime import date, datetime, time
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

EventType = Literal["learning", "interview", "application", "networking", "other"]


class CalendarEventBase(BaseModel):
    title: str = Field(min_length=1, max_length=140)
    description: str = Field(default="", max_length=2000)
    event_date: date
    start_time: time | None = None
    end_time: time | None = None
    event_type: EventType = "learning"
    reminder_minutes: int | None = Field(default=None, ge=0, le=10080)
    completed: bool = False

    @model_validator(mode="after")
    def _validate_times(self) -> CalendarEventBase:
        if self.start_time and self.end_time and self.end_time < self.start_time:
            raise ValueError("end_time must be after start_time")
        return self


class CalendarEventCreate(CalendarEventBase):
    pass


class CalendarEventUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=140)
    description: str | None = Field(default=None, max_length=2000)
    event_date: date | None = None
    start_time: time | None = None
    end_time: time | None = None
    event_type: EventType | None = None
    reminder_minutes: int | None = Field(default=None, ge=0, le=10080)
    completed: bool | None = None


class CalendarEventOut(CalendarEventBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: datetime
    updated_at: datetime


class CalendarEventListResponse(BaseModel):
    items: list[CalendarEventOut]
    total: int


class CalendarReminderItem(BaseModel):
    event: CalendarEventOut
    starts_at: datetime
    remind_at: datetime
    due: bool
    minutes_until_start: int


class CalendarReminderListResponse(BaseModel):
    items: list[CalendarReminderItem]
    total: int
