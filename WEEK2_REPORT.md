# Week 2 Report — AI Career Compass

**Scope:** Toolchain upgrade, a real migrations runner, container images, and
continuous integration on top of the Week 1 foundation.

**Status:** Complete and verified locally.

---

## 1. Executive summary

Week 1 delivered the product; Week 2 makes it shippable. The frontend now runs on
the current Vite/Vitest line with **zero audited vulnerabilities** (including dev
dependencies). The schema is managed by **Alembic** instead of manual SQL, both
services have production-style **Docker images**, and **GitHub Actions** runs the
full quality gate on every push and pull request.

No product behaviour changed. All Week 1 tests still pass, and coverage grew by
seven tests around the migration SQL splitter and first-party auth. (Authentication
was later moved fully into Neon; see the post-Week 2 note at the end.)

---

## 2. What was delivered

| Area | Change |
| --- | --- |
| Frontend toolchain | Vite 5 → **8.4.2** (Rolldown), Vitest 2 → **5.1.2**, plugin-react 4 → **6.3.1**, jsdom 25 → **31.2.0**. |
| Build config | Migrated object `manualChunks` to Rolldown's `codeSplitting.groups`; replaced `__dirname` with `import.meta.dirname`. |
| Migrations | Added Alembic 1.20 with an async `env.py` and initial revision; the revision wraps the reviewed SQL file statement-by-statement. |
| Docker | Multi-stage frontend image (Node 24 → nginx 1.29), non-root backend image (Python 3.13), health checks, `.dockerignore` files. |
| Compose | `docker-compose.yml` with API + web, health-gated startup and a one-shot `migrate` profile. |
| CI | `.github/workflows/ci.yml` with backend, frontend, migrations and Docker jobs. |
| Docs | README, architecture and database docs updated; root `.env.example` for Compose. |

---

## 3. Toolchain upgrade

The Week 1 report flagged Vite 5 / Vitest 2 development-tool advisories and
scheduled a dedicated upgrade. That upgrade is now done:

- `npm audit` reports **0 vulnerabilities** across the whole dependency tree, not
  only production.
- Vitest 5 requires Node **22.12+**; CI pins Node 24 and the README states the new
  minimum.
- Vite 8 bundles with Rolldown. The old object form of `manualChunks` is not
  supported, so chunking moved to `codeSplitting.groups` with explicit vendor
  groups (React, charts, Radix). The production build keeps the same vendor chunks
  plus the app entry.
- Type-check, tests and build are unchanged from the caller's perspective.

---

## 4. Migrations with Alembic

### Design

`backend/db/migrations/0001_initial_schema.sql` remains the authoritative DDL and
is still usable with `psql`. The Alembic revision reads that file and applies each
statement, preserving one source of truth.

A small splitter (`app/db/sql.py`) breaks the script on top-level semicolons while
ignoring semicolons inside:

- single-quoted strings,
- dollar-quoted `plpgsql` function bodies,
- line comments.

This is required because asyncpg rejects multi-statement prepared queries. The
splitter has unit tests, including a check that the bundled schema file yields the
four table definitions and the trigger function.

### Configuration

- `ALEMBIC_DATABASE_URL` takes precedence; otherwise the application
  `DATABASE_URL` is used and normalised by the existing settings validator.
- `alembic.ini` stores no credentials.
- CI applies, rolls back and re-applies the migration against PostgreSQL 17.

---

## 5. Containerisation

### Backend (`backend/Dockerfile`)

- Python 3.13 slim, runtime requirements only.
- Non-root `app` user.
- `uvicorn` with proxy headers on port 8000.
- `HEALTHCHECK` probes `/health/live`.

### Frontend (`frontend/Dockerfile`, `frontend/nginx.conf`)

- Multi-stage: `npm ci` + Vite build, then nginx alpine.
- `VITE_API_BASE_URL` defaults to `/api/v1`; it is the only frontend build arg.
- nginx proxies `/api/` and `/health` to `backend:8000`, serves hashed assets with
  immutable caching, applies security headers and falls back to `index.html` for
  client-side routes.

### Compose (`docker-compose.yml`)

- API + web services with restart policies and health-gated startup.
- `--profile tools` migration service (`alembic upgrade head`).
- Runtime secrets come from a git-ignored root `.env`; `DATABASE_URL`,
  `JWT_SECRET` and SMTP credentials are passed only to the backend. The frontend
  build receives only `VITE_API_BASE_URL`.

---

## 6. Continuous integration

`.github/workflows/ci.yml` runs on pushes to `main`, pull requests and manual
dispatch, with concurrency cancellation:

| Job | Steps |
| --- | --- |
| Backend | Python 3.13, pip cache, Ruff, pytest. |
| Frontend | Node 24, npm cache, `npm ci`, type-check, Vitest, production build. |
| Migrations | PostgreSQL 17 service, upgrade → downgrade → upgrade. |
| Docker | Buildx build of both images (no push). |

No repository secrets are required.

---

## 7. Verification

| Check | Command | Result |
| --- | --- | --- |
| Backend tests | `python -m pytest` | **39 passed** |
| Backend lint | `python -m ruff check .` | **All checks passed** |
| Frontend type-check | `npm run typecheck` | **Passed** |
| Frontend tests | `npm run test` | **7 passed** |
| Production build | `npm run build` | **Passed** (Vite 8 / Rolldown) |
| Dependency audit | `npm audit` | **0 vulnerabilities** |
| Compose config | `docker compose config --quiet` | **Valid** |
| Backend image | `docker build backend` | **Built** |
| Frontend image | `docker build frontend` | **Built** |
| Migration upgrade | `alembic upgrade head` on PostgreSQL 17.12 | **Applied**; 4 tables + `alembic_version`, 4 triggers, checks and indexes present |
| Migration rollback | `alembic downgrade base` | **Applied**; 0 application tables remain |
| Migration re-apply | `alembic upgrade head` | **Applied** |
| Live auth smoke test | register → me → profile → login → reset against PostgreSQL 17 | **Passed** (201/200, 401 for bad password, 409 for duplicate, single-use reset) |
| Container smoke test | API + nginx containers against a live PostgreSQL | `/health` 200, `/` 200, `/dashboard` SPA fallback 200, proxied `/api` returns 401 without a token |

The CI workflow itself was validated by parsing the YAML and by reproducing every
job locally; it has not yet executed on GitHub from this environment.

---

## 8. Notes and trade-offs

- **Migrations are hand-authored, not autogenerated.** The initial revision
  intentionally mirrors the reviewed SQL (triggers, check constraints, indexes)
  rather than the ORM metadata. Running `alembic check` therefore reports expected
  differences in column types/defaults and index names. Future revisions should be
  generated against this baseline.
- **The signing key is a runtime secret.** Docker BuildKit never receives
  `JWT_SECRET`; only the backend container does. Rotating it invalidates existing
  sessions.
- **nginx resolves the `backend` upstream at startup.** Compose starts the web
  container only after the API is healthy, so this is safe. Running the image alone
  requires a reachable `backend` host.
- **Local migration verification used Docker.** PostgreSQL 17.12 was started in a
  container for the upgrade/downgrade cycle; Neon credentials were not available.

---

## 9. Next steps (remaining environment-dependent work)

1. **Live services:** apply `alembic upgrade head` (including `0003_product_depth`)
   to Neon and exercise registration → profile write → resume save against the
   real database.
2. **Deployment target:** publish the images and set runtime secrets, health-check
   paths and CORS origins per environment.
3. **Browser tests:** add Playwright end-to-end tests once live credentials or a
   deployed preview exist, then wire them into CI.

---

## 10. Post-Week 2 update — Neon-only authentication

Supabase Auth has been removed. Accounts now live in Neon alongside the rest of the
application data:

- `users` stores emails, Argon2id password hashes and last sign-in timestamps.
- `password_reset_tokens` stores SHA-256 digests of single-use reset tokens.
- `profiles.id` is a foreign key to `users.id` with `on delete cascade`.
- The API issues and verifies its own HS256 access tokens.
- Alembic revision `0002_auth_users` introduces the new tables and constraint.
- The frontend stores the bearer token in `localStorage`; `@supabase/supabase-js`
  and all Supabase configuration have been removed.

Password-reset emails use optional SMTP settings. Without SMTP, development builds
expose the reset link in the API response and server log; production requires SMTP
for the full email flow.

---

## 11. Post-Week 2 update — Observability & product depth

The remaining engineering items identified in Section 9 have been implemented and
verified locally:

- **Observability & error tracking:** added thread-safe in-process metrics
  (`app/core/metrics.py`) exported at `GET /metrics` (Prometheus text format) and
  `GET /api/v1/health/metrics` (JSON summary), plus a global unhandled exception
  handler returning structured `500` responses with `request_id`.
- **Assistant SSE streaming:** added `POST /api/v1/assistant/chat/stream` with live
  Groq token streaming and automatic fallback to chunked guided streaming, wired to
  progressive rendering in the frontend (`AssistantPage`) and `proxy_buffering off`
  in `frontend/nginx.conf`.
- **Live job feed:** `GET /api/v1/jobs/recommendations` now supports `source=live`
  (backed by `LIVE_JOBS_FEED_URL` with TTL caching and automatic curated fallback)
  plus a source selector and external posting links in `JobsPage`.
- **Resume file storage & download:** added `resume_files` table (migration
  `0003_product_depth`) and `GET /api/v1/resumes/{id}/download` with a download
  action in `ResumePage`.
- **Calendar reminders & `.ics` export:** added `reminder_minutes` on
  `calendar_events` (migration `0003_product_depth`), `GET /api/v1/calendar/reminders`,
  and `GET /api/v1/calendar/events/export.ics` (with `VALARM` triggers), plus
  reminder UI and `.ics` export in `CalendarPage`.
- **Account deletion:** added `DELETE /api/v1/auth/me` (cascading across all
  user tables) and a Delete Account action in `SettingsPage`.
- **Verification after final edits:** backend `pytest` **46 passed**, `ruff check .`
  **passed**, frontend `typecheck` **passed**, Vitest **9 passed**, and Vite
  production build **passed**.

---

## 12. Bottom line

The Week 1 foundation is now upgraded, reproducible, observable, and feature-complete
for all offline-verifiable Week 2 engineering items. Schema changes go through
Alembic (`0001`–`0003`), both services build as containers, and the full
test/lint/build gate passes. The remaining work is live-environment execution
(Neon migration run, image publishing, and Playwright browser tests).
