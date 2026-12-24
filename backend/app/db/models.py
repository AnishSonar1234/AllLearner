"""Database models for profiles and career-planning data."""

from __future__ import annotations

import uuid
from datetime import date, datetime, time

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    Time,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

JsonType = JSON().with_variant(JSONB(), "postgresql")


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    email: Mapped[str] = mapped_column(String(320), nullable=False, unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_sign_in_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    token_hash: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True, index=True
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Profile(TimestampMixin, Base):
    __tablename__ = "profiles"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    email: Mapped[str] = mapped_column(String(320), nullable=False, default="")
    full_name: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    headline: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    target_role: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    location: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    bio: Mapped[str] = mapped_column(Text, nullable=False, default="")
    avatar_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    skills: Mapped[list[str]] = mapped_column(JsonType, nullable=False, default=list)


class Resume(TimestampMixin, Base):
    __tablename__ = "resumes"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    extracted_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    ats_score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    analysis: Mapped[dict] = mapped_column(JsonType, nullable=False, default=dict)


class ResumeFile(Base):
    __tablename__ = "resume_files"

    resume_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("resumes.id", ondelete="CASCADE"),
        primary_key=True,
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(
        String(120), nullable=False, default="application/octet-stream"
    )
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    content: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Roadmap(TimestampMixin, Base):
    __tablename__ = "roadmaps"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    target_role: Mapped[str] = mapped_column(String(120), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    items: Mapped[list[dict]] = mapped_column(JsonType, nullable=False, default=list)


class CalendarEvent(TimestampMixin, Base):
    __tablename__ = "calendar_events"
    __table_args__ = (
        CheckConstraint(
            "priority IN ('high', 'medium', 'low')",
            name="calendar_events_priority_check",
        ),
        CheckConstraint(
            "source IN ('manual', 'ai_timetable', 'roadmap', 'interview')",
            name="calendar_events_source_check",
        ),
        CheckConstraint(
            "status IN ('scheduled', 'completed', 'missed', 'rescheduled')",
            name="calendar_events_status_check",
        ),
        Index("ix_calendar_events_user_date_status", "user_id", "event_date", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    event_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    start_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    end_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    event_type: Mapped[str] = mapped_column(String(32), nullable=False, default="learning")
    reminder_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    priority: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    source: Mapped[str] = mapped_column(String(24), nullable=False, default="manual")
    roadmap_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("learning_roadmaps.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    module_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("roadmap_modules.id", ondelete="SET NULL"),
        nullable=True,
    )
    skill: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="UTC")
    is_locked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="scheduled")


class UserPreferences(TimestampMixin, Base):
    __tablename__ = "user_preferences"
    __table_args__ = (
        CheckConstraint(
            "daily_study_hours >= 0.5 AND daily_study_hours <= 16",
            name="user_preferences_daily_hours_check",
        ),
        CheckConstraint(
            "weekly_study_hours >= 1 AND weekly_study_hours <= 80",
            name="user_preferences_weekly_hours_check",
        ),
        CheckConstraint(
            "session_duration_minutes >= 15 AND session_duration_minutes <= 240",
            name="user_preferences_session_dur_check",
        ),
        CheckConstraint(
            "break_duration_minutes >= 0 AND break_duration_minutes <= 60",
            name="user_preferences_break_dur_check",
        ),
        CheckConstraint(
            "default_reminder_minutes >= 0 AND default_reminder_minutes <= 10080",
            name="user_preferences_reminder_check",
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("profiles.id", ondelete="CASCADE"),
        primary_key=True,
    )
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="UTC")
    daily_study_hours: Mapped[float] = mapped_column(Float, nullable=False, default=2.0)
    weekly_study_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    preferred_study_days: Mapped[list[str]] = mapped_column(
        JsonType, nullable=False, default=lambda: ["mon", "tue", "wed", "thu", "fri", "sat"]
    )
    preferred_start_time: Mapped[time] = mapped_column(
        Time, nullable=False, default=lambda: time(18, 0)
    )
    preferred_end_time: Mapped[time] = mapped_column(
        Time, nullable=False, default=lambda: time(21, 0)
    )
    session_duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    break_duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    default_reminder_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    email_notifications: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    in_app_notifications: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class StudySession(TimestampMixin, Base):
    __tablename__ = "study_sessions"
    __table_args__ = (
        CheckConstraint(
            "priority IN ('high', 'medium', 'low')",
            name="study_sessions_priority_check",
        ),
        CheckConstraint(
            "status IN ('scheduled', 'completed', 'missed', 'rescheduled', 'cancelled')",
            name="study_sessions_status_check",
        ),
        CheckConstraint(
            "source IN ('manual', 'ai_timetable', 'roadmap')",
            name="study_sessions_source_check",
        ),
        CheckConstraint(
            "planned_minutes >= 15 AND planned_minutes <= 480",
            name="study_sessions_planned_min_check",
        ),
        CheckConstraint(
            "actual_minutes >= 0 AND actual_minutes <= 720",
            name="study_sessions_actual_min_check",
        ),
        CheckConstraint(
            "end_time > start_time",
            name="study_sessions_time_order_check",
        ),
        Index("ix_study_sessions_user_date", "user_id", "session_date"),
        Index("ix_study_sessions_user_status_date", "user_id", "status", "session_date"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    calendar_event_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("calendar_events.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    roadmap_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("learning_roadmaps.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    module_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("roadmap_modules.id", ondelete="SET NULL"),
        nullable=True,
    )
    topic_key: Mapped[str | None] = mapped_column(String(160), nullable=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    skill: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    priority: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    session_date: Mapped[date] = mapped_column(Date, nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="UTC")
    planned_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    actual_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="scheduled")
    source: Mapped[str] = mapped_column(String(24), nullable=False, default="manual")
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Notification(TimestampMixin, Base):
    __tablename__ = "notifications"
    __table_args__ = (
        UniqueConstraint("user_id", "dedupe_key", name="uq_notifications_user_dedupe"),
        CheckConstraint(
            "notification_type IN ('upcoming_task', 'missed_deadline', 'learning_milestone', 'application_update', 'system')",
            name="notifications_type_check",
        ),
        CheckConstraint(
            "severity IN ('info', 'success', 'warning', 'error')",
            name="notifications_severity_check",
        ),
        Index("ix_notifications_user_read_created", "user_id", "is_read", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    notification_type: Mapped[str] = mapped_column(String(32), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="info")
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False, default="")
    action_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    dedupe_key: Mapped[str | None] = mapped_column(String(160), nullable=True)
    metadata_json: Mapped[dict] = mapped_column(JsonType, nullable=False, default=dict)
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Job(TimestampMixin, Base):
    __tablename__ = "jobs"
    __table_args__ = (
        UniqueConstraint("source", "external_id", name="uq_jobs_source_external_id"),
        CheckConstraint("work_mode IN ('remote', 'hybrid', 'onsite')", name="jobs_work_mode_check"),
        CheckConstraint(
            "experience_level IN ('entry', 'mid', 'senior')",
            name="jobs_experience_level_check",
        ),
        Index("ix_jobs_source_posted_at", "source", "posted_at"),
        Index("ix_jobs_work_mode_level", "work_mode", "experience_level"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    source: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    external_id: Mapped[str] = mapped_column(String(180), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    company: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    company_details: Mapped[dict] = mapped_column(JsonType, nullable=False, default=dict)
    location: Mapped[str] = mapped_column(String(160), nullable=False, default="", index=True)
    work_mode: Mapped[str] = mapped_column(String(20), nullable=False, default="remote", index=True)
    remote: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    experience_level: Mapped[str] = mapped_column(
        String(20), nullable=False, default="mid", index=True
    )
    min_experience_years: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_experience_years: Mapped[int | None] = mapped_column(Integer, nullable=True)
    experience_requirements: Mapped[str] = mapped_column(String(240), nullable=False, default="")
    education_requirement: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    employment_type: Mapped[str] = mapped_column(String(40), nullable=False, default="Full-time")
    category: Mapped[str] = mapped_column(String(80), nullable=False, default="Engineering")
    salary_range: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    salary_min: Mapped[int | None] = mapped_column(Integer, nullable=True)
    salary_max: Mapped[int | None] = mapped_column(Integer, nullable=True)
    salary_currency: Mapped[str] = mapped_column(String(10), nullable=False, default="USD")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    responsibilities: Mapped[list[str]] = mapped_column(JsonType, nullable=False, default=list)
    required_skills: Mapped[list[str]] = mapped_column(JsonType, nullable=False, default=list)
    preferred_skills: Mapped[list[str]] = mapped_column(JsonType, nullable=False, default=list)
    apply_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    posted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class SavedJob(TimestampMixin, Base):
    __tablename__ = "saved_jobs"
    __table_args__ = (
        UniqueConstraint("user_id", "job_id", name="uq_saved_jobs_user_job"),
        Index("ix_saved_jobs_user_created", "user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")


class Application(TimestampMixin, Base):
    __tablename__ = "applications"
    __table_args__ = (
        UniqueConstraint("user_id", "job_id", name="uq_applications_user_job"),
        CheckConstraint(
            "status IN ('saved', 'applied', 'interviewing', 'selected', 'rejected')",
            name="applications_status_check",
        ),
        Index("ix_applications_user_status", "user_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="applied", index=True
    )
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    interview_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class JobMatchResult(TimestampMixin, Base):
    __tablename__ = "job_match_results"
    __table_args__ = (
        UniqueConstraint("user_id", "job_id", name="uq_job_match_results_user_job"),
        CheckConstraint(
            "match_score BETWEEN 0 AND 100",
            name="job_match_results_score_range",
        ),
        Index("ix_job_match_results_user_score", "user_id", "match_score"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    resume_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("resumes.id", ondelete="SET NULL"),
        nullable=True,
    )
    match_score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    skill_score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    semantic_score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    experience_score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    education_score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    matched_skills: Mapped[list[str]] = mapped_column(JsonType, nullable=False, default=list)
    missing_skills: Mapped[list[str]] = mapped_column(JsonType, nullable=False, default=list)
    experience_compatibility: Mapped[str] = mapped_column(
        String(64), nullable=False, default=""
    )
    education_compatibility: Mapped[str] = mapped_column(
        String(64), nullable=False, default=""
    )
    recommendation_explanation: Mapped[str] = mapped_column(Text, nullable=False, default="")
    ai_analysis: Mapped[dict] = mapped_column(JsonType, nullable=False, default=dict)
    ai_enhanced: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    profile_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False, default="")


class ChatConversation(TimestampMixin, Base):
    __tablename__ = "chat_conversations"
    __table_args__ = (
        Index("ix_chat_conversations_user_last_msg", "user_id", "last_message_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False, default="New conversation")
    context_metadata: Mapped[dict] = mapped_column(JsonType, nullable=False, default=dict)
    last_message_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )


class ChatMessageRecord(Base):
    __tablename__ = "chat_messages"
    __table_args__ = (
        CheckConstraint("role IN ('user', 'assistant')", name="chat_messages_role_check"),
        Index("ix_chat_messages_conversation_created", "conversation_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("chat_conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    mode: Mapped[str | None] = mapped_column(String(24), nullable=True)
    model: Mapped[str | None] = mapped_column(String(120), nullable=True)
    sources: Mapped[list[dict]] = mapped_column(JsonType, nullable=False, default=list)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completion_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class RagDocumentChunk(TimestampMixin, Base):
    __tablename__ = "rag_document_chunks"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "source_type",
            "source_id",
            "chunk_index",
            name="uq_rag_chunks_user_source_idx",
        ),
        Index("ix_rag_chunks_user_source", "user_id", "source_type", "source_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    source_id: Mapped[str] = mapped_column(String(120), nullable=False)
    source_label: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    metadata_json: Mapped[dict] = mapped_column(JsonType, nullable=False, default=dict)
    embedding_provider: Mapped[str] = mapped_column(String(60), nullable=False, default="local")
    embedding_model: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    embedding_dim: Mapped[int] = mapped_column(Integer, nullable=False, default=256)
    embedding_json: Mapped[list[float]] = mapped_column(JsonType, nullable=False, default=list)


class Course(TimestampMixin, Base):
    __tablename__ = "courses"
    __table_args__ = (
        CheckConstraint(
            "resource_type IN ('docs', 'course', 'youtube', 'tutorial', 'project')",
            name="courses_resource_type_check",
        ),
        CheckConstraint(
            "difficulty IN ('beginner', 'intermediate', 'advanced')",
            name="courses_difficulty_check",
        ),
        CheckConstraint(
            "estimated_hours >= 1 AND estimated_hours <= 200",
            name="courses_estimated_hours_check",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    skill: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    provider: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    resource_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    url: Mapped[str] = mapped_column(String(1000), nullable=False, unique=True)
    difficulty: Mapped[str] = mapped_column(
        String(24), nullable=False, default="beginner", index=True
    )
    estimated_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=4)
    is_free: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    tags: Mapped[list[str]] = mapped_column(JsonType, nullable=False, default=list)


class SkillAssessment(TimestampMixin, Base):
    __tablename__ = "skill_assessments"
    __table_args__ = (
        UniqueConstraint("user_id", "skill", name="uq_skill_assessments_user_skill"),
        CheckConstraint(
            "proficiency IN ('strong', 'intermediate', 'beginner', 'missing')",
            name="skill_assessments_proficiency_check",
        ),
        CheckConstraint(
            "confidence_score >= 0 AND confidence_score <= 100",
            name="skill_assessments_confidence_check",
        ),
        CheckConstraint(
            "source IN ('user_confirmed', 'assessment', 'roadmap_completed', 'profile_unverified')",
            name="skill_assessments_source_check",
        ),
        Index("ix_skill_assessments_user_prof", "user_id", "proficiency"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    skill: Mapped[str] = mapped_column(String(100), nullable=False)
    proficiency: Mapped[str] = mapped_column(String(24), nullable=False, default="missing")
    confidence_score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="user_confirmed")
    evidence_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    user_confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    last_assessed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class LearningRoadmap(TimestampMixin, Base):
    __tablename__ = "learning_roadmaps"
    __table_args__ = (
        CheckConstraint(
            "hours_per_week >= 1 AND hours_per_week <= 40",
            name="learning_roadmaps_hours_check",
        ),
        CheckConstraint(
            "duration_weeks >= 1 AND duration_weeks <= 24",
            name="learning_roadmaps_duration_check",
        ),
        CheckConstraint(
            "readiness_score >= 0 AND readiness_score <= 100",
            name="learning_roadmaps_readiness_check",
        ),
        CheckConstraint(
            "progress_pct >= 0 AND progress_pct <= 100",
            name="learning_roadmaps_progress_check",
        ),
        CheckConstraint(
            "status IN ('active', 'completed', 'archived')",
            name="learning_roadmaps_status_check",
        ),
        Index("ix_learning_roadmaps_user_active", "user_id", "is_active", "updated_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    target_role: Mapped[str] = mapped_column(String(120), nullable=False)
    target_job_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("jobs.id", ondelete="SET NULL"),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    hours_per_week: Mapped[int] = mapped_column(Integer, nullable=False, default=6)
    duration_weeks: Mapped[int] = mapped_column(Integer, nullable=False, default=6)
    career_priorities: Mapped[list[str]] = mapped_column(JsonType, nullable=False, default=list)
    ai_analysis: Mapped[dict] = mapped_column(JsonType, nullable=False, default=dict)
    readiness_score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    progress_pct: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    generation_mode: Mapped[str] = mapped_column(String(24), nullable=False, default="deterministic")
    generation_model: Mapped[str | None] = mapped_column(String(120), nullable=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="active")


class RoadmapModule(TimestampMixin, Base):
    __tablename__ = "roadmap_modules"
    __table_args__ = (
        UniqueConstraint("roadmap_id", "order_index", name="uq_roadmap_modules_order"),
        CheckConstraint(
            "priority IN ('high', 'medium', 'low')",
            name="roadmap_modules_priority_check",
        ),
        CheckConstraint(
            "status IN ('not_started', 'in_progress', 'completed')",
            name="roadmap_modules_status_check",
        ),
        CheckConstraint(
            "progress_pct >= 0 AND progress_pct <= 100",
            name="roadmap_modules_progress_check",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    roadmap_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("learning_roadmaps.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    week_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    weekly_goal: Mapped[str] = mapped_column(Text, nullable=False, default="")
    focus_skills: Mapped[list[str]] = mapped_column(JsonType, nullable=False, default=list)
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")
    estimated_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=6)
    daily_tasks: Mapped[list[dict]] = mapped_column(JsonType, nullable=False, default=list)
    practical_exercises: Mapped[list[str]] = mapped_column(JsonType, nullable=False, default=list)
    project_milestone: Mapped[str] = mapped_column(Text, nullable=False, default="")
    course_ids: Mapped[list[str]] = mapped_column(JsonType, nullable=False, default=list)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="not_started")
    progress_pct: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class UserProgress(TimestampMixin, Base):
    __tablename__ = "user_progress"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "module_id",
            "topic_key",
            name="uq_user_progress_user_mod_topic",
        ),
        CheckConstraint(
            "status IN ('not_started', 'in_progress', 'completed')",
            name="user_progress_status_check",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    roadmap_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("learning_roadmaps.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    module_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("roadmap_modules.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    topic_key: Mapped[str] = mapped_column(String(160), nullable=False)
    skill: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="not_started")
    hours_spent: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
