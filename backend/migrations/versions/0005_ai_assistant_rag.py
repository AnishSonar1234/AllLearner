"""AI Career Assistant conversations, messages, and RAG document chunks.

Revision ID: 0005_ai_assistant_rag
Revises: 0004_jobs_matching_tracker
Create Date: 2026-12-21

Adds ``chat_conversations``, ``chat_messages``, and ``rag_document_chunks`` (plus
optional ``pgvector`` extension/column/index when supported on Neon).
The authoritative DDL lives in ``backend/db/migrations/0005_ai_assistant_rag.sql``.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from alembic import op

from app.db.sql import split_sql_statements

revision: str = "0005_ai_assistant_rag"
down_revision: str | None = "0004_jobs_matching_tracker"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SQL_FILE = (
    Path(__file__).resolve().parents[2]
    / "db"
    / "migrations"
    / "0005_ai_assistant_rag.sql"
)


def upgrade() -> None:
    sql = _SQL_FILE.read_text(encoding="utf-8")
    for statement in split_sql_statements(sql):
        op.execute(statement)


def downgrade() -> None:
    for statement in (
        "drop table if exists public.rag_document_chunks cascade",
        "drop table if exists public.chat_messages cascade",
        "drop table if exists public.chat_conversations cascade",
    ):
        op.execute(statement)
