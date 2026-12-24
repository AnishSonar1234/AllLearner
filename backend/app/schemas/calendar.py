"""Calendar, study session, preferences, and AI timetable schemas."""

from __future__ import annotations

from datetime import date, datetime, time
from typing import Literal
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

EventType = Literal["learning", "interview", "application", "networking", "other"]
EventPriority = Literal["high", "medium", "low"]
EventSource = Literal["manual", "ai_timetable", "roadmap", "interview"]
EventStatus = Literal["scheduled", "completed", "missed", "rescheduled"]
SessionStatus = Literal["scheduled", "completed", "missed", "rescheduled", "cancelled"]
SessionSource = Literal["manual", "ai_timetable", "roadmap"]
WeekdayCode = Literal["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


_KNOWN_FALLBACK_TIMEZONES = {
    "UTC",
    "GMT",
    "Etc/UTC",
    "Asia/Kolkata",
    "Asia/Calcutta",
    "America/New_York",
    "America/Chicago",
    "America/Denver",
    "America/Los_Angeles",
    "Europe/London",
    "Europe/Berlin",
    "Europe/Paris",
    "Asia/Singapore",
    "Asia/Tokyo",
    "Asia/Dubai",
    "Australia/Sydney",
}


def _validate_tz_name(value: str) -> str:
    cleaned = (value or "UTC").strip()
    try:
        ZoneInfo(cleaned)
        return cleaned
    except (ZoneInfoNotFoundError, KeyError, ValueError) as exc:
        # On minimal Windows Python environments without the optional `tzdata` package,
        # `ZoneInfo` cannot locate even "UTC"; still accept well-known IANA names.
        if cleaned in _KNOWN_FALLBACK_TIMEZONES:
            return cleaned
        raise ValueError(f"Invalid IANA timezone: {cleaned}") from exc


class CalendarEventBase(BaseModel):
    title: str = Field(min_length=1, max_length=140)
    description: str = Field(default="", max_length=2000)
    event_date: date
    start_time: time | None = None
    end_time: time | None = None
    event_type: EventType = "learning"
    reminder_minutes: int | None = Field(default=None, ge=0, le=10080)
    completed: bool = False
    priority: EventPriority = "medium"
    source: EventSource = "manual"
    roadmap_id: UUID | None = None
    module_id: UUID | None = None
    skill: str = Field(default="", max_length=100)
    timezone: str = Field(default="UTC", max_length=64)
    is_locked: bool = False
    status: EventStatus = "scheduled"

    @field_validator("timezone")
    @classmethod
    def _check_timezone(cls, value: str) -> str:
        return _validate_tz_name(value)

    @model_validator(mode="after")
    def _validate_times(self) -> CalendarEventBase:
        if self.start_time and self.end_time and self.end_time < self.start_time:
            raise ValueError("end_time must be after start_time")
        if self.completed and self.status == "scheduled":
            self.status = "completed"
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
    priority: EventPriority | None = None
    skill: str | None = Field(default=None, max_length=100)
    timezone: str | None = Field(default=None, max_length=64)
    is_locked: bool | None = None
    status: EventStatus | None = None

    @field_validator("timezone")
    @classmethod
    def _check_timezone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _validate_tz_name(value)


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


# ---------------------------------------------------------------------------
# User study & scheduling preferences
# ---------------------------------------------------------------------------


class UserPreferencesBase(BaseModel):
    timezone: str = Field(default="UTC", max_length=64)
    daily_study_hours: float = Field(default=2.0, ge=0.5, le=16.0)
    weekly_study_hours: int = Field(default=10, ge=1, le=80)
    preferred_study_days: list[WeekdayCode] = Field(
        default_factory=lambda: ["mon", "tue", "wed", "thu", "fri", "sat"],
        min_length=1,
        max_length=7,
    )
    preferred_start_time: time = Field(default_factory=lambda: time(18, 0))
    preferred_end_time: time = Field(default_factory=lambda: time(21, 0))
    session_duration_minutes: int = Field(default=60, ge=15, le=240)
    break_duration_minutes: int = Field(default=15, ge=0, le=60)
    default_reminder_minutes: int = Field(default=30, ge=0, le=10080)
    email_notifications: bool = True
    in_app_notifications: bool = True

    @field_validator("timezone")
    @classmethod
    def _check_timezone(cls, value: str) -> str:
        return _validate_tz_name(value)

    @field_validator("preferred_study_days")
    @classmethod
    def _dedupe_days(cls, value: list[WeekdayCode]) -> list[WeekdayCode]:
        seen: list[WeekdayCode] = []
        for day in value:
            if day not in seen:
                seen.append(day)
        return seen

    @model_validator(mode="after")
    def _check_time_window(self) -> UserPreferencesBase:
        if self.preferred_end_time <= self.preferred_start_time:
            raise ValueError("preferred_end_time must be after preferred_start_time")
        return self


class UserPreferencesUpdate(BaseModel):
    timezone: str | None = Field(default=None, max_length=64)
    daily_study_hours: float | None = Field(default=None, ge=0.5, le=16.0)
    weekly_study_hours: int | None = Field(default=None, ge=1, le=80)
    preferred_study_days: list[WeekdayCode] | None = Field(default=None, min_length=1, max_length=7)
    preferred_start_time: time | None = None
    preferred_end_time: time | None = None
    session_duration_minutes: int | None = Field(default=None, ge=15, le=240)
    break_duration_minutes: int | None = Field(default=None, ge=0, le=60)
    default_reminder_minutes: int | None = Field(default=None, ge=0, le=10080)
    email_notifications: bool | None = None
    in_app_notifications: bool | None = None

    @field_validator("timezone")
    @classmethod
    def _check_timezone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _validate_tz_name(value)


class UserPreferencesOut(UserPreferencesBase):
    model_config = ConfigDict(from_attributes=True)

    user_id: UUID
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Study sessions
# ---------------------------------------------------------------------------


class StudySessionCreate(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    skill: str = Field(default="", max_length=100)
    priority: EventPriority = "medium"
    session_date: date
    start_time: time
    end_time: time
    timezone: str = Field(default="UTC", max_length=64)
    roadmap_id: UUID | None = None
    module_id: UUID | None = None
    topic_key: str | None = Field(default=None, max_length=160)
    notes: str = Field(default="", max_length=2000)

    @field_validator("timezone")
    @classmethod
    def _check_timezone(cls, value: str) -> str:
        return _validate_tz_name(value)

    @model_validator(mode="after")
    def _check_times(self) -> StudySessionCreate:
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be after start_time")
        return self


class StudySessionUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    skill: str | None = Field(default=None, max_length=100)
    priority: EventPriority | None = None
    session_date: date | None = None
    start_time: time | None = None
    end_time: time | None = None
    actual_minutes: int | None = Field(default=None, ge=0, le=720)
    status: SessionStatus | None = None
    notes: str | None = Field(default=None, max_length=2000)


class StudySessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    calendar_event_id: UUID | None = None
    roadmap_id: UUID | None = None
    module_id: UUID | None = None
    topic_key: str | None = None
    title: str
    skill: str
    priority: EventPriority
    session_date: date
    start_time: time
    end_time: time
    timezone: str
    planned_minutes: int
    actual_minutes: int
    status: SessionStatus
    source: SessionSource
    notes: str
    completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class StudySessionListResponse(BaseModel):
    items: list[StudySessionOut]
    total: int
    total_planned_minutes: int = 0
    total_actual_minutes: int = 0


# ---------------------------------------------------------------------------
# AI Timetable generator
# ---------------------------------------------------------------------------


class GroqTimetableTaskSuggestion(BaseModel):
    """Structured task ordering suggestion from Groq (validated deterministically)."""

    task_id: str = Field(min_length=1, max_length=120)
    priority: EventPriority = "medium"
    rationale: str = Field(default="", max_length=240)
    suggested_day_offset: int | None = Field(default=None, ge=0, le=30)


class GroqTimetablePayload(BaseModel):
    """Validated JSON schema expected from Groq for AI timetable planning."""

    strategy_summary: str = Field(default="", max_length=500)
    suggestions: list[GroqTimetableTaskSuggestion] = Field(default_factory=list, max_length=60)


class TimetableGenerateRequest(BaseModel):
    start_date: date | None = None
    days: int = Field(default=7, ge=1, le=28)
    roadmap_id: UUID | None = None
    include_ai: bool = True
    regenerate: bool = False
    preserve_existing: bool = True
    max_sessions: int = Field(default=18, ge=1, le=40)


class TimetableConflictNote(BaseModel):
    task_title: str
    reason: str


class TimetableGenerateResponse(BaseModel):
    mode: Literal["ai", "deterministic"]
    model: str | None = None
    strategy_summary: str
    timezone: str
    start_date: date
    end_date: date
    created_events: list[CalendarEventOut]
    created_sessions: list[StudySessionOut]
    skipped_tasks: list[TimetableConflictNote] = Field(default_factory=list)
    preserved_existing_count: int = 0
    total_scheduled_minutes: int = 0
    roadmap_id: UUID | None = None
    roadmap_title: str = ""
    warnings: list[str] = Field(default_factory=list)


class RescheduleEventRequest(BaseModel):
    event_date: date
    start_time: time | None = None
    end_time: time | None = None
    allow_overlap: bool = False

    @model_validator(mode="after")
    def _validate_times(self) -> RescheduleEventRequest:
        if self.start_time and self.end_time and self.end_time <= self.start_time:
            raise ValueError("end_time must be after start_time")
        return self


class RecoverMissedRequest(BaseModel):
    start_date: date | None = None
    days: int = Field(default=7, ge=1, le=21)
    include_ai: bool = False


class RecoverMissedResponse(BaseModel):
    recovered_events: list[CalendarEventOut]
    unscheduled: list[TimetableConflictNote] = Field(default_factory=list)
    timezone: str
    message: str
