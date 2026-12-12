"""First-party authentication tables.

Revision ID: 0002_auth_users
Revises: 0001_initial_schema
Create Date: 2026-12-12

Adds ``users`` and ``password_reset_tokens`` and links ``profiles`` to an
account. The DDL lives in ``backend/db/migrations/0002_auth_users.sql`` so the
same statements can be inspected and applied with psql.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from alembic import op

from app.db.sql import split_sql_statements

revision: str = "0002_auth_users"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SQL_FILE = (
    Path(__file__).resolve().parents[2] / "db" / "migrations" / "0002_auth_users.sql"
)


def upgrade() -> None:
    sql = _SQL_FILE.read_text(encoding="utf-8")
    for statement in split_sql_statements(sql):
        op.execute(statement)


def downgrade() -> None:
    for statement in (
        "alter table public.profiles drop constraint if exists profiles_id_fkey",
        "drop table if exists public.password_reset_tokens cascade",
        "drop table if exists public.users cascade",
    ):
        op.execute(statement)
