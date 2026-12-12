"""Resume file storage and calendar reminders.

Revision ID: 0003_product_depth
Revises: 0002_auth_users
Create Date: 2026-12-12

Adds ``resume_files`` for optional binary resume downloads and
``calendar_events.reminder_minutes`` for scheduled reminders. The authoritative
DDL lives in ``backend/db/migrations/0003_product_depth.sql``.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from alembic import op

from app.db.sql import split_sql_statements

revision: str = "0003_product_depth"
down_revision: str | None = "0002_auth_users"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SQL_FILE = (
    Path(__file__).resolve().parents[2] / "db" / "migrations" / "0003_product_depth.sql"
)


def upgrade() -> None:
    sql = _SQL_FILE.read_text(encoding="utf-8")
    for statement in split_sql_statements(sql):
        op.execute(statement)


def downgrade() -> None:
    for statement in (
        "alter table public.calendar_events drop constraint if exists calendar_events_reminder_non_negative",
        "alter table public.calendar_events drop column if exists reminder_minutes",
        "drop table if exists public.resume_files cascade",
    ):
        op.execute(statement)
