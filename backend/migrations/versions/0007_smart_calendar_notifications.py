"""Week 6 smart calendar, study sessions, preferences, and notifications.

Revision ID: 0007_smart_calendar_week6
Revises: 0006_skill_gap_learning_planner
Create Date: 2026-12-24

Extends ``calendar_events`` and adds ``user_preferences``, ``study_sessions``,
and ``notifications`` while preserving all existing tables and data.
The authoritative DDL lives in
``backend/db/migrations/0007_smart_calendar_notifications.sql``.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from alembic import op

from app.db.sql import split_sql_statements

revision: str = "0007_smart_calendar_week6"
down_revision: str | None = "0006_skill_gap_learning_planner"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SQL_FILE = (
    Path(__file__).resolve().parents[2]
    / "db"
    / "migrations"
    / "0007_smart_calendar_notifications.sql"
)


def upgrade() -> None:
    sql = _SQL_FILE.read_text(encoding="utf-8")
    for statement in split_sql_statements(sql):
        op.execute(statement)


def downgrade() -> None:
    for statement in (
        "drop table if exists public.notifications cascade",
        "drop table if exists public.study_sessions cascade",
        "drop table if exists public.user_preferences cascade",
        "drop index if exists ix_calendar_events_user_date_status",
        "drop index if exists ix_calendar_events_roadmap_id",
        "alter table public.calendar_events drop constraint if exists calendar_events_status_check",
        "alter table public.calendar_events drop constraint if exists calendar_events_source_check",
        "alter table public.calendar_events drop constraint if exists calendar_events_priority_check",
        "alter table public.calendar_events drop column if exists status",
        "alter table public.calendar_events drop column if exists is_locked",
        "alter table public.calendar_events drop column if exists timezone",
        "alter table public.calendar_events drop column if exists skill",
        "alter table public.calendar_events drop column if exists module_id",
        "alter table public.calendar_events drop column if exists roadmap_id",
        "alter table public.calendar_events drop column if exists source",
        "alter table public.calendar_events drop column if exists priority",
    ):
        op.execute(statement)
