# Database

AI Career Compass uses **Neon PostgreSQL** as its single application database.
Accounts, password-reset tokens, profiles and every feature record live in the same
database and are linked with foreign keys.

- `DATABASE_URL` — Neon **pooled** connection string used by the FastAPI API.
- `DATABASE_URL_UNPOOLED` — Neon **direct** connection string, used only for
  migrations, `psql` and other schema work.

The backend connects with async SQLAlchemy + asyncpg. Tests use an isolated SQLite
database with the same ORM models.

- Alembic revisions: [`backend/migrations/versions/`](../backend/migrations/versions/)
- DDL executed by revisions: [`backend/db/migrations/`](../backend/db/migrations/)
- ORM models: [`backend/app/db/models.py`](../backend/app/db/models.py)
- Session/engine: [`backend/app/db/session.py`](../backend/app/db/session.py)

```mermaid
erDiagram
  users ||--|| profiles : "id"
  users ||--o{ password_reset_tokens : "user_id"
  profiles ||--o{ resumes : "user_id"
  profiles ||--o{ roadmaps : "user_id"
  profiles ||--o{ calendar_events : "user_id"
  profiles ||--o{ saved_jobs : "user_id"
  profiles ||--o{ applications : "user_id"
  profiles ||--o{ job_match_results : "user_id"
  profiles ||--o{ chat_conversations : "user_id"
  chat_conversations ||--o{ chat_messages : "conversation_id"
  profiles ||--o{ rag_document_chunks : "user_id"
  jobs ||--o{ saved_jobs : "job_id"
  jobs ||--o{ applications : "job_id"
  jobs ||--o{ job_match_results : "job_id"

  users {
    uuid id PK
    varchar email UK
    varchar password_hash
    varchar full_name
    boolean is_active
    timestamptz last_sign_in_at
    timestamptz created_at
    timestamptz updated_at
  }

  password_reset_tokens {
    uuid id PK
    uuid user_id FK
    varchar token_hash UK
    timestamptz expires_at
    timestamptz used_at
    timestamptz created_at
  }

  profiles {
    uuid id PK
    text email
    text full_name
    text headline
    text target_role
    text location
    text bio
    text avatar_url
    jsonb skills
    timestamptz created_at
    timestamptz updated_at
  }

  resumes {
    uuid id PK
    uuid user_id FK
    text filename
    text content_type
    int size_bytes
    text extracted_text
    int ats_score
    jsonb analysis
    timestamptz created_at
    timestamptz updated_at
  }

  roadmaps {
    uuid id PK
    uuid user_id FK
    text target_role
    text summary
    jsonb items
    timestamptz created_at
    timestamptz updated_at
  }

  calendar_events {
    uuid id PK
    uuid user_id FK
    text title
    text description
    date event_date
    time start_time
    time end_time
    text event_type
    boolean completed
    timestamptz created_at
    timestamptz updated_at
  }
```

---

## Tables

### `public.users`

One row per account. The API owns registration, login and session tokens.

| Column | Type | Constraints / defaults |
| --- | --- | --- |
| `id` | `uuid` | PK, `default gen_random_uuid()` |
| `email` | `varchar(320)` | `not null`, unique (stored lower-case) |
| `password_hash` | `varchar(255)` | `not null` — Argon2id hash |
| `full_name` | `varchar(120)` | `not null default ''` |
| `is_active` | `boolean` | `not null default true` |
| `last_sign_in_at` | `timestamptz` | nullable |
| `created_at` | `timestamptz` | `not null default now()` |
| `updated_at` | `timestamptz` | `not null default now()` |

Index: `ix_users_email (email)`.

Emails are normalised to lower-case before lookup and insert, so duplicate
registration is rejected case-insensitively.

### `public.password_reset_tokens`

Single-use password-reset links. Only a SHA-256 digest of the token is stored.

| Column | Type | Constraints / defaults |
| --- | --- | --- |
| `id` | `uuid` | PK, `default gen_random_uuid()` |
| `user_id` | `uuid` | `not null`, FK → `users(id)` `on delete cascade` |
| `token_hash` | `varchar(64)` | `not null`, unique |
| `expires_at` | `timestamptz` | `not null` |
| `used_at` | `timestamptz` | nullable |
| `created_at` | `timestamptz` | `not null default now()` |

Indexes: `ix_password_reset_tokens_token_hash (token_hash)` and
`ix_password_reset_tokens_user_id (user_id)`.

Requesting a new link deletes any outstanding tokens for that account. Completing a
reset marks the token `used_at` so it cannot be replayed.

### `public.profiles`

One row per account. `id` is the account id and has a foreign key to `users.id`.

| Column | Type | Constraints / defaults |
| --- | --- | --- |
| `id` | `uuid` | PK, FK → `users(id)` `on delete cascade` |
| `email` | `text` | `not null default ''` |
| `full_name` | `text` | `not null default ''` |
| `headline` | `text` | `not null default ''` |
| `target_role` | `text` | `not null default ''` |
| `location` | `text` | `not null default ''` |
| `bio` | `text` | `not null default ''` |
| `avatar_url` | `text` | nullable |
| `skills` | `jsonb` | `not null default '[]'` |
| `created_at` | `timestamptz` | `not null default now()` |
| `updated_at` | `timestamptz` | `not null default now()` |

Skills are stored as a JSON array of strings. The API trims, de-duplicates
(case-insensitive), caps the list at 50 and each item at 80 characters.

Registration creates the profile in the same transaction as the account. The API
also creates it lazily via `get_or_create_profile()` for accounts created before
this flow or seeded manually. That helper covers `GET /profiles/me`,
`PATCH /profiles/me`, resume analysis, roadmap generation, calendar creation and
analytics. If two requests race, the primary-key conflict is caught and the
existing row is returned.

### `public.resumes`

Stores analysis metadata and extracted text. **The uploaded binary is never
stored.**

| Column | Type | Constraints / defaults |
| --- | --- | --- |
| `id` | `uuid` | PK, `default gen_random_uuid()` |
| `user_id` | `uuid` | `not null`, FK → `profiles(id)` `on delete cascade` |
| `filename` | `text` | `not null` |
| `content_type` | `text` | `not null default ''` |
| `size_bytes` | `int` | `not null default 0`, `check (size_bytes >= 0)` |
| `extracted_text` | `text` | `not null default ''` |
| `ats_score` | `int` | `not null default 0`, `check (between 0 and 100)` |
| `analysis` | `jsonb` | `not null default '{}'` — sections, skills, suggestions, stats |
| `created_at` | `timestamptz` | `not null default now()` |
| `updated_at` | `timestamptz` | `not null default now()` |

Index: `resumes_user_created_idx (user_id, created_at desc)` for history and
trend queries.

### `public.roadmaps`

| Column | Type | Constraints / defaults |
| --- | --- | --- |
| `id` | `uuid` | PK, `default gen_random_uuid()` |
| `user_id` | `uuid` | `not null`, FK → `profiles(id)` `on delete cascade` |
| `target_role` | `text` | `not null` |
| `summary` | `text` | `not null default ''` |
| `items` | `jsonb` | `not null default '[]'` — ordered stages with tasks/resources |
| `created_at` | `timestamptz` | `not null default now()` |
| `updated_at` | `timestamptz` | `not null default now()` |

Index: `roadmaps_user_updated_idx (user_id, updated_at desc)` for the "latest"
and list views. Task completion is stored inside `items`; the API recomputes
`completed_tasks`, `total_tasks` and `progress_pct` on read/update.

### `public.calendar_events`

| Column | Type | Constraints / defaults |
| --- | --- | --- |
| `id` | `uuid` | PK, `default gen_random_uuid()` |
| `user_id` | `uuid` | `not null`, FK → `profiles(id)` `on delete cascade` |
| `title` | `text` | `not null`, `char_length between 1 and 140` |
| `description` | `text` | `not null default ''` |
| `event_date` | `date` | `not null` |
| `start_time` | `time` | nullable |
| `end_time` | `time` | nullable |
| `event_type` | `text` | `not null default 'learning'`, check in `learning, interview, application, networking, other` |
| `completed` | `boolean` | `not null default false` |
| `created_at` | `timestamptz` | `not null default now()` |
| `updated_at` | `timestamptz` | `not null default now()` |

Constraints and index:

- `calendar_events_time_order`: `start_time is null or end_time is null or end_time >= start_time`
- `calendar_events_user_date_idx (user_id, event_date)`

---

## Triggers

### `set_updated_at()`

A `before update` trigger is attached to each table and sets
`new.updated_at = now()`. The ORM also has `onupdate=func.now()`, so timestamps
stay correct whether changes come from the API or direct SQL.

### Profile provisioning

Registration inserts the account and profile in one transaction. No database
trigger is required, which keeps the schema portable to any PostgreSQL provider.

---

## Security model

There is **no row-level security** on Neon, because Neon is never queried directly
from the browser. All traffic goes through the FastAPI API.

Every data query in the API includes the verified token subject:

```python
select(Resume).where(Resume.id == resume_id, Resume.user_id == user.id)
```

This is the authorisation boundary. The `users.id` value is placed in the token's
`sub` claim by the API, so a caller can only create or read rows for their own
identity. `PATCH`/`DELETE` handlers also scope by `user.id` and return `404` for
rows owned by someone else.

Database credentials and `JWT_SECRET` stay on the backend and are never exposed
through `VITE_*` variables.

---

## Applying migrations

Alembic is the supported migration runner. Each revision executes the reviewed SQL
file in `backend/db/migrations/`, so the two paths cannot drift.

### Alembic (recommended)

```bash
cd backend
export ALEMBIC_DATABASE_URL="$DATABASE_URL_UNPOOLED"   # PowerShell: $env:ALEMBIC_DATABASE_URL="..."
alembic upgrade head
alembic current
```

`ALEMBIC_DATABASE_URL` is optional; the application `DATABASE_URL` is used when it
is unset. Use the **direct** URL for schema changes, as Neon recommends.

- `0001_initial_schema` creates `profiles`, `resumes`, `roadmaps` and
  `calendar_events`, their triggers and indexes.
- `0002_auth_users` creates `users` and `password_reset_tokens`, then adds
  `profiles.id → users.id`.
- `0003_product_depth` creates `resume_files` (FK → `resumes.id` `on delete cascade`)
  for original resume downloads and adds `calendar_events.reminder_minutes`.
- `0004_jobs_matching_tracker` creates `jobs`, `saved_jobs`, `applications`, and
  `job_match_results`.
- `0005_ai_assistant_rag` creates `chat_conversations`, `chat_messages`, and
  `rag_document_chunks`, and conditionally enables the `pgvector` extension,
  adds `embedding vector(256)`, and creates an HNSW cosine index when supported.
- `upgrade` splits each SQL file into single statements (asyncpg does not accept
  multi-statement prepared queries) and applies them in order.
- `downgrade base` drops the tables, the `set_updated_at` function and the
  `pgcrypto` extension.
- `alembic downgrade base && alembic upgrade head` is exactly what CI runs against
  PostgreSQL 17.

### `psql` with the direct URL

```bash
psql "$DATABASE_URL_UNPOOLED" -f backend/db/migrations/0001_initial_schema.sql
psql "$DATABASE_URL_UNPOOLED" -f backend/db/migrations/0002_auth_users.sql
```

The scripts are idempotent (`create ... if not exists`, `drop trigger if exists`),
so running them directly remains safe. Note that this path does not populate
`alembic_version`; use Alembic on any database you intend to migrate later.

### Local-only shortcut

`AUTO_CREATE_TABLES=true` makes `init_db()` call SQLAlchemy `create_all` at
startup. This is convenient for a throwaway database but **does not** create the
`updated_at` triggers, indexes or check constraints. Use Alembic for anything
beyond local experiments.

---

## Neon connection details

Neon gives two connection strings:

| URL | Host | Use |
| --- | --- | --- |
| `DATABASE_URL` | ends in `-pooler` | The FastAPI app (PgBouncer, transaction mode). |
| `DATABASE_URL_UNPOOLED` | no `-pooler` | Migrations, `psql`, backups. |

Example:

```text
postgresql://neondb_owner:password@ep-cool-darkness-123456-pooler.us-east-2.aws.neon.tech/neondb?sslmode=require&channel_binding=require
```

The backend normalises this before handing it to asyncpg:

- `postgres://` and `postgresql://` become `postgresql+asyncpg://`
- `sslmode=require` becomes asyncpg's `ssl=require`
- `channel_binding=require` is removed (asyncpg negotiates SCRAM itself)
- pooler hints (`pgbouncer`, `connection_limit`, `schema`) are removed

`pool_pre_ping=True` and `pool_recycle=1800` are enabled, so connections closed by
Neon's scale-to-zero are replaced instead of reused.

---

## Week 3 Job Finder & Application Tracker Tables (`0004_jobs_matching_tracker`)

- **`public.jobs`**: Normalized job postings from curated and external providers with unique constraint `uq_jobs_source_external_id (source, external_id)` and indexes on `source`, `title`, `company`, `location`, `work_mode`, `experience_level`, and `posted_at`.
- **`public.saved_jobs`**: User bookmarks (`user_id` FK → `profiles.id` CASCADE, `job_id` FK → `jobs.id` CASCADE, unique `(user_id, job_id)`).
- **`public.applications`**: Per-user application lifecycle (`saved`, `applied`, `interviewing`, `selected`, `rejected`), notes, `applied_at`, and `interview_date` (unique `(user_id, job_id)`).
- **`public.job_match_results`**: Cached hybrid scores (`match_score`, `skill_score`, `semantic_score`, `experience_score`, `education_score`), matched/missing skills, compatibility labels, and Groq contextual analysis (`ai_analysis` JSONB, `ai_enhanced` boolean, `profile_fingerprint`).

---

## Local and test databases

- Tests set `DATABASE_URL=sqlite+aiosqlite:///test_app.db` (see
  `backend/tests/conftest.py`). JSON columns fall back to SQLite's `JSON`, and UUIDs
  use SQLAlchemy's `Uuid` type.
- The same ORM models are used in production with PostgreSQL `JSONB`.
- Tests never touch Neon.

---

## Data lifecycle and ownership

- Deleting a user cascades to the profile, which cascades to resumes, roadmaps and
  calendar events. Password-reset tokens cascade directly from the user.
- Deleting a profile is not exposed through the API yet; use SQL or admin tooling
  if needed.
- Resume binaries are not retained. Only extracted text and analysis JSON live in
  `resumes`.
- Deleting an analysis, roadmap or event via the API removes the row permanently.
- There is no soft-delete, archival or retention scheduler yet.

Manual account cleanup:

```sql
delete from public.users where id = '<user-uuid>';
```

---

## Useful queries

```sql
-- Profile completeness snapshot
select
  id,
  (full_name <> '')::int + (headline <> '')::int + (target_role <> '')::int
  + (location <> '')::int + (bio <> '')::int
  + (jsonb_array_length(skills) > 0)::int as filled_fields
from public.profiles;

-- Accounts created per week
select date_trunc('week', created_at) as week, count(*)
from public.users
group by 1
order by 1 desc;

-- Latest resume score per user
select distinct on (user_id) user_id, ats_score, created_at
from public.resumes
order by user_id, created_at desc;

-- Roadmap task completion
select
  id,
  target_role,
  jsonb_array_length(items) as stages,
  (
    select count(*)
    from jsonb_array_elements(items) as stage,
         jsonb_array_elements(stage -> 'tasks') as task
    where (task ->> 'completed')::boolean
  ) as completed_tasks
from public.roadmaps;

-- Upcoming commitments
select title, event_date, start_time, event_type
from public.calendar_events
where completed = false and event_date >= current_date
order by event_date, start_time;
```

---

## Week 6 Schema Additions (`0007_smart_calendar_week6`)

Extended **`calendar_events`**:
- `priority` (`high` | `medium` | `low`), `source` (`manual` | `ai_timetable` | `roadmap` | `interview`), `status` (`scheduled` | `completed` | `missed` | `rescheduled`)
- `roadmap_id` FK (`learning_roadmaps.id ON DELETE SET NULL`), `module_id` FK (`roadmap_modules.id ON DELETE SET NULL`)
- `skill`, `timezone` (IANA), `is_locked` (preserves commitments on timetable regeneration)
- Indexes: `ix_calendar_events_roadmap_id`, `ix_calendar_events_user_date_status`

Added tables:
- **`user_preferences`**: PK `user_id` FK (`profiles.id`), `timezone`, `daily_study_hours`, `weekly_study_hours`, `preferred_study_days` JSONB, `preferred_start_time`, `preferred_end_time`, `session_duration_minutes`, `break_duration_minutes`, `default_reminder_minutes`, `email_notifications`, `in_app_notifications`
- **`study_sessions`**: linked to `profiles.id`, optional `calendar_events.id`, `learning_roadmaps.id`, `roadmap_modules.id`; tracks `session_date`, `start_time`, `end_time`, `timezone`, `planned_minutes`, `actual_minutes`, `status`, `source`, `completed_at`; indexed on `(user_id, session_date)` and `(user_id, status, session_date)`
- **`notifications`**: `user_id` FK, `notification_type`, `severity`, `title`, `message`, `action_url`, `dedupe_key` (`UNIQUE (user_id, dedupe_key)`), `metadata_json`, `is_read`, `read_at`; indexed on `(user_id, is_read, created_at desc)`

---

## Future schema work

- Keep Alembic (using `DATABASE_URL_UNPOOLED`) as the only way columns change.
- Use Neon branches for preview environments and migration rehearsal.
- Add a `resume_files` table or object storage bucket if originals must be kept.
- Add `roadmap_task_events` for a full audit trail of progress changes.
- Add notification preferences and delivery logs for calendar reminders.
- Add an account-deletion endpoint that removes the user row and cascades.
- Store refresh-token or session revocation records if long-lived sessions are
  needed.
- Consider `profiles.search_vector` and a GIN index if role/skill search grows.
