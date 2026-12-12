"""Initial schema: profiles, resumes, roadmaps and calendar events.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-12

The authoritative DDL lives in ``backend/db/migrations/0001_initial_schema.sql``
so the same statements can be applied with psql. This revision executes that
file statement-by-statement, which keeps a single source of truth while making
Alembic the supported migration runner.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from alembic import op

from app.db.sql import split_sql_statements

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SQL_FILE = (
    Path(__file__).resolve().parents[2] / "db" / "migrations" / "0001_initial_schema.sql"
)


def upgrade() -> None:
    sql = _SQL_FILE.read_text(encoding="utf-8")
    for statement in split_sql_statements(sql):
        op.execute(statement)


def downgrade() -> None:
    for statement in (
        "drop table if exists public.calendar_events cascade",
        "drop table if exists public.roadmaps cascade",
        "drop table if exists public.resumes cascade",
        "drop table if exists public.profiles cascade",
        "drop function if exists public.set_updated_at()",
        "drop extension if exists pgcrypto",
    ):
        op.execute(statement)
