"""Tests for the SQL script splitter used by the initial migration."""

from __future__ import annotations

from pathlib import Path

from app.db.sql import split_sql_statements

SCHEMA_FILE = (
    Path(__file__).resolve().parents[1]
    / "db"
    / "migrations"
    / "0001_initial_schema.sql"
)
AUTH_SCHEMA_FILE = (
    Path(__file__).resolve().parents[1]
    / "db"
    / "migrations"
    / "0002_auth_users.sql"
)
PRODUCT_DEPTH_FILE = (
    Path(__file__).resolve().parents[1]
    / "db"
    / "migrations"
    / "0003_product_depth.sql"
)
JOBS_TRACKER_FILE = (
    Path(__file__).resolve().parents[1]
    / "db"
    / "migrations"
    / "0004_jobs_matching_tracker.sql"
)


def test_splits_top_level_statements() -> None:
    statements = split_sql_statements(
        "create table a (id int);\ncreate table b (id int);\n"
    )
    assert statements == [
        "create table a (id int)",
        "create table b (id int)",
    ]


def test_keeps_dollar_quoted_function_body_intact() -> None:
    sql = """
    create or replace function public.touch()
    returns trigger
    language plpgsql
    as $$
    begin
      new.updated_at = now();
      return new;
    end;
    $$;

    create table public.example (id int);
    """
    statements = split_sql_statements(sql)
    assert len(statements) == 2
    assert "return new;" in statements[0]
    assert statements[0].endswith("$$")
    assert statements[1] == "create table public.example (id int)"


def test_ignores_semicolons_in_strings_and_comments() -> None:
    sql = "insert into t values ('a;b'); -- keep; together\nselect 1;"
    statements = split_sql_statements(sql)
    assert len(statements) == 2
    assert statements[0] == "insert into t values ('a;b')"
    # The leading comment is intentionally kept with the next statement.
    assert statements[1].endswith("select 1")


def test_initial_schema_file_produces_executable_statements() -> None:
    statements = split_sql_statements(SCHEMA_FILE.read_text(encoding="utf-8"))
    lowered = [statement.lower() for statement in statements]

    assert any("create extension if not exists" in item for item in lowered)
    assert any("create or replace function public.set_updated_at" in item for item in lowered)
    for table in ("profiles", "resumes", "roadmaps", "calendar_events"):
        assert any(f"create table if not exists public.{table}" in item for item in lowered)


def test_auth_schema_file_produces_executable_statements() -> None:
    statements = split_sql_statements(AUTH_SCHEMA_FILE.read_text(encoding="utf-8"))
    lowered = [statement.lower() for statement in statements]

    for table in ("users", "password_reset_tokens"):
        assert any(f"create table if not exists public.{table}" in item for item in lowered)
    assert any("foreign key (id) references public.users (id)" in item for item in lowered)


def test_product_depth_schema_file_produces_executable_statements() -> None:
    statements = split_sql_statements(PRODUCT_DEPTH_FILE.read_text(encoding="utf-8"))
    lowered = [statement.lower() for statement in statements]

    assert any("create table if not exists public.resume_files" in item for item in lowered)
    assert any("add column if not exists reminder_minutes" in item for item in lowered)
    assert any("calendar_events_reminder_non_negative" in item for item in lowered)


def test_jobs_matching_tracker_schema_file_produces_executable_statements() -> None:
    statements = split_sql_statements(JOBS_TRACKER_FILE.read_text(encoding="utf-8"))
    lowered = [statement.lower() for statement in statements]

    for table in ("jobs", "saved_jobs", "applications", "job_match_results"):
        assert any(f"create table if not exists public.{table}" in item for item in lowered)
    assert any("uq_jobs_source_external_id" in item for item in lowered)
