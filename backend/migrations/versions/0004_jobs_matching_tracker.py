"""Job finder, AI match results and application tracker tables.

Revision ID: 0004_jobs_matching_tracker
Revises: 0003_product_depth
Create Date: 2026-12-14

Adds ``jobs``, ``saved_jobs``, ``applications``, and ``job_match_results``.
The authoritative DDL lives in ``backend/db/migrations/0004_jobs_matching_tracker.sql``.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from alembic import op

from app.db.sql import split_sql_statements

revision: str = "0004_jobs_matching_tracker"
down_revision: str | None = "0003_product_depth"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SQL_FILE = (
    Path(__file__).resolve().parents[2]
    / "db"
    / "migrations"
    / "0004_jobs_matching_tracker.sql"
)


def upgrade() -> None:
    sql = _SQL_FILE.read_text(encoding="utf-8")
    for statement in split_sql_statements(sql):
        op.execute(statement)


def downgrade() -> None:
    for statement in (
        "drop table if exists public.job_match_results cascade",
        "drop table if exists public.applications cascade",
        "drop table if exists public.saved_jobs cascade",
        "drop table if exists public.jobs cascade",
    ):
        op.execute(statement)
