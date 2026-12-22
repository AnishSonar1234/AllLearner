"""Week 5 AI Skill Gap Analyzer and Learning Planner tables.

Revision ID: 0006_skill_gap_learning_planner
Revises: 0005_ai_assistant_rag
Create Date: 2026-12-22

Adds ``courses``, ``skill_assessments``, ``learning_roadmaps``,
``roadmap_modules``, and ``user_progress`` while preserving all existing tables.
The authoritative DDL lives in ``backend/db/migrations/0006_skill_gap_learning_planner.sql``.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from alembic import op

from app.db.sql import split_sql_statements

revision: str = "0006_skill_gap_learning_planner"
down_revision: str | None = "0005_ai_assistant_rag"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SQL_FILE = (
    Path(__file__).resolve().parents[2]
    / "db"
    / "migrations"
    / "0006_skill_gap_learning_planner.sql"
)


def upgrade() -> None:
    sql = _SQL_FILE.read_text(encoding="utf-8")
    for statement in split_sql_statements(sql):
        op.execute(statement)


def downgrade() -> None:
    for statement in (
        "drop table if exists public.user_progress cascade",
        "drop table if exists public.roadmap_modules cascade",
        "drop table if exists public.learning_roadmaps cascade",
        "drop table if exists public.skill_assessments cascade",
        "drop table if exists public.courses cascade",
    ):
        op.execute(statement)
