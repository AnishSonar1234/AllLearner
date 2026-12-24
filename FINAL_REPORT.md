# AI Career Compass — Final Report (Week 6)

**Date:** 2026-12-24  
**Scope:** Smart Calendar (FullCalendar), AI Timetable Generator, Neon PostgreSQL schema & live migration (`0007_smart_calendar_week6`), integrated Dashboard Analytics, In-App Notifications, end-to-end Module Integration, Security & Performance hardening, Deployment configurations, Automated Testing, and Documentation.

---

## 1. Completed Features

### 1.1 Smart Calendar (FullCalendar)
- Replaced the custom month-only grid with **FullCalendar v6** (`@fullcalendar/react`, `daygrid`, `timegrid`, `list`, `interaction`) supporting:
  - **Daily** (`timeGridDay`), **Weekly** (`timeGridWeek`), **Monthly** (`dayGridMonth`), and **List/Agenda** (`listWeek`) views.
  - Task creation (click any date/time slot or **Add task**), editing, deletion, completion toggling, locking commitments, and study reminders.
  - **Drag-and-drop & resize rescheduling** backed by `POST /api/v1/calendar/events/{id}/reschedule` with automatic rollback and toast notification on time conflicts (`409 Conflict`).
  - Timezone-aware reminders banner and `.ics` calendar export (`Export .ics`).

### 1.2 AI Timetable Generator & Study Preferences
- Added `backend/app/services/timetable_service.py` using:
  - Active Week 5 `LearningRoadmap` / `RoadmapModule` (with fallback to legacy Week 1 `Roadmap`).
  - Skill proficiency priorities (`SkillAssessment`: missing/beginner boosted).
  - User study preferences (`user_preferences`: IANA timezone, daily/weekly hours, preferred days & time window, session/break durations, default reminder).
  - Upcoming interview & application deadlines.
  - Existing calendar events (locked & manual commitments preserved).
- **Groq AI + Deterministic Backend Validation**:
  - Groq suggests task priorities, rationales, and day offsets via `GroqService.structured_completion_with_usage()` (ignores hallucinated task IDs).
  - Deterministic backend scheduler enforces non-overlapping slots (`[start, end)` check), respects task durations and break buffers, enforces daily/weekly hour caps, preserves existing events, and gracefully falls back to deterministic scheduling on Groq timeout, `429`, or invalid JSON.
  - Supports **Regenerate** (replaces only unlocked AI-generated events), **Reschedule**, manual editing, and **Recover Missed Tasks** (`POST /api/v1/calendar/timetable/recover-missed`).

### 1.3 Neon PostgreSQL Database (`0007_smart_calendar_week6`)
- Extended `calendar_events` with `priority`, `source`, `roadmap_id` FK, `module_id` FK, `skill`, `timezone`, `is_locked`, `status`, and composite indexes.
- Added normalized tables with foreign keys, check constraints, triggers, and user-scoped indexes:
  - `user_preferences`
  - `study_sessions`
  - `notifications` (with `UNIQUE (user_id, dedupe_key)`)
- **Applied cleanly to live Neon PostgreSQL** (`alembic upgrade head` → `0007_smart_calendar_week6 (head)`).
- Caught and fixed a real PostgreSQL issue: shortened revision ID from 33 chars (`0007_smart_calendar_notifications`) to 25 chars (`0007_smart_calendar_week6`) to fit Alembic's `VARCHAR(32)` `alembic_version.version_num` column.

### 1.4 Dashboard & Progress Analytics
- Upgraded `backend/app/services/analytics_service.py`, `dashboard-page.tsx`, and `progress-page.tsx` to aggregate **real Neon database data**:
  - Resume compatibility score (latest & best ATS score + trend).
  - Recommended jobs count, saved count, top & average match scores.
  - Total applications, status funnel, upcoming interviews, and interview rate %.
  - Skill completion % (from `skill_assessments` and active roadmap progress).
  - Learning hours (total, this week, planned this week, completed/missed/scheduled sessions).
  - Weekly productivity chart (completed tasks & learning hours over 6 weeks).
  - Upcoming tasks list & missed task recovery prompt.

### 1.5 End-to-End Module Integration
- **Resume → Skill Gaps → Learning Roadmap → Smart Calendar**: Verified in automated E2E tests.
- **Job Recommendations & Applications**: Status changes automatically create in-app `application_update` notifications and update analytics.
- **AI Chatbot (RAG)**: Updated `rag_service.py` to also index Week 5 `SkillAssessment`, active `LearningRoadmap`, and upcoming `CalendarEvent` chunks (strictly scoped to `user_id`).
- **Notifications**: Wired `notification_service.py` + `NotificationBell` header dropdown for upcoming tasks, missed deadlines, learning milestones (module/roadmap completion, skill promotion), and application status updates.

### 1.6 Security, Performance & Production Readiness
- **Rate Limiting**: Added `RateLimitMiddleware` (`rate_limit.py`) with tiered sliding-window per-IP budgets (`auth`, `ai`, `upload`, `general`), `429 Too Many Requests`, `Retry-After`, and `X-RateLimit-*` headers.
- **File Upload Hardening**: Added PDF (`%PDF-`) and DOCX (`PK\x03\x04`) magic-byte header validation in `resume_service.py`; fixed deprecated `HTTP_413_REQUEST_ENTITY_TOO_LARGE` → `HTTP_413_CONTENT_TOO_LARGE`.
- **Security Headers**: Added `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, and `Permissions-Policy`.
- **Neon / PgBouncer Pooling**: Added configurable `pool_size`, `max_overflow`, `pool_recycle`, `pool_timeout`, and `statement_cache_size=0` for `asyncpg` compatibility with Neon's transaction pooler.
- **Structured Logging & Health Checks**: Added JSON logging formatter (`LOG_JSON=true` in production) and `GET /health/ready` (`200` when DB connected & auth configured, `503` otherwise).
- **Timezone Compatibility**: Added `tzdata>=2024.1` to `requirements.txt` and safe UTC/IANA fallback so timezone validation works consistently on Windows and Linux.

### 1.7 Deployment Configurations & Documentation
- Added [`frontend/vercel.json`](frontend/vercel.json) (Vercel SPA rewrite + security headers).
- Added [`render.yaml`](render.yaml) (Render Blueprint with `preDeployCommand: alembic upgrade head`, `/health/live`, Neon pooling env vars, zero committed secrets).
- Added [`backend/railway.json`](backend/railway.json) (Railway Dockerfile deploy + pre-deploy migration + health check).
- Created [`docs/deployment.md`](docs/deployment.md) and updated [`docs/api.md`](docs/api.md), [`docs/database.md`](docs/database.md), [`docs/architecture.md`](docs/architecture.md), and [`.env.example`](.env.example).

---

## 2. Test Results (Verified)

| Check | Command | Result |
| --- | --- | --- |
| Backend full pytest suite | `backend\.venv\Scripts\python.exe -m pytest backend\tests` | **87 passed, 0 failed** (7.14s) |
| Backend lint (`ruff`) | `backend\.venv\Scripts\python.exe -m ruff check backend` | **All checks passed (0 errors)** |
| Alembic offline SQL (`0006 -> 0007`) | `alembic upgrade 0006_skill_gap_learning_planner:0007_smart_calendar_week6 --sql` | **Valid PostgreSQL DDL generated** |
| Live Neon migration | `alembic upgrade head && alembic current` | **`0007_smart_calendar_week6 (head)`** |
| Frontend TypeScript check | `npm --prefix frontend run typecheck` | **Passed** |
| Frontend Vitest suite | `npm --prefix frontend run test` | **17 passed, 0 failed** (2 test files) |
| Frontend production build | `npm --prefix frontend run build` | **Passed** (1.86s, `dist/` built cleanly) |

New Week 6 test coverage (`backend/tests/test_week6_smart_calendar.py` & `frontend/src/test/week6.test.tsx`):
- Migration SQL splitter verification for `0007_smart_calendar_notifications.sql`
- Authentication checks (`401` on all new routes without JWT)
- Preferences CRUD & IANA timezone validation
- Deterministic overlap detection (`409 Conflict`) & rescheduling
- AI Timetable Generator with mocked Groq JSON + deterministic fallback on `GroqTimeoutError`, `GroqRateLimitError`, and `GroqValidationError` + locked commitment preservation on regeneration
- Missed task detection, notification sync, deduplication, and automated recovery
- Full E2E integration: Profile → Resume → Skill Gaps → Roadmap → Topic Completion (notification) → Application Status (notification) → Integrated Dashboard Analytics
- Security checks: cross-user isolation (`404`), fake PDF magic-byte rejection (`422`), security headers, `/health/ready`, and sliding-window rate limiter unit test
- Frontend tests: FullCalendar Month/Week/Day views + AI Timetable dialog, NotificationBell unread badge + mark all read

---

## 3. Database Status

- **Primary Database:** Existing **Neon PostgreSQL** instance (no second database introduced).
- **Current Live Alembic Revision:** `0007_smart_calendar_week6 (head)`.
- **Verified Tables Added/Updated:** `calendar_events` (extended), `user_preferences`, `study_sessions`, `notifications`.

---

## 4. Deployment Status & URLs

> **Honest Status:** Live cloud deployment to Vercel and Render/Railway has **not** been executed from this local workspace because neither the Vercel, Render, nor Railway CLIs or platform credentials are installed here.

| Component | Target Platform | Config File | Live URL |
| --- | --- | --- | --- |
| Frontend | Vercel | `frontend/vercel.json` | *Pending user deployment* |
| Backend | Render or Railway | `render.yaml` / `backend/railway.json` | *Pending user deployment* |
| Database | Neon PostgreSQL | `backend/migrations/` | **Live & migrated (`0007_smart_calendar_week6`)** |

See [`docs/deployment.md`](docs/deployment.md) for step-by-step instructions to complete the Vercel and Render/Railway deploys using the existing Neon database.

---

## 5. Known Limitations & Security Advisory

1. **In-process rate limiter:** `RateLimitMiddleware` stores sliding-window counters in process memory (effective for single-instance deploys; use Redis if scaling to multiple backend replicas).
2. **Tracked credentials file notice:** `student_credentials.txt` exists in the repository root and is tracked in Git. Consider removing it from Git history and rotating any shared demo credentials before making the repository public.
3. **Browser E2E & visual QA:** Vitest + JSDOM tests passed; interactive visual QA in a real browser against deployed Vercel/Render URLs should be performed after cloud deployment.
4. **Live Groq API smoke test:** Groq integration is verified via mocked tests including timeout/429/invalid-JSON fallbacks; run a live smoke test once `GROQ_API_KEY` is configured on Render/Railway.
5. **Email delivery for reminders:** In-app notifications are fully implemented and persisted; outbound email notifications require SMTP credentials (`SMTP_HOST`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM`).
6. **Minor FastAPI/Starlette deprecation warnings:** 2 non-blocking warnings remain in pytest output (`TestClient` `httpx2` notice and `HTTP_422_UNPROCESSABLE_ENTITY` alias).
