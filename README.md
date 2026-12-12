# AI Career Compass

An AI-assisted career guidance workspace that turns a resume, a target role and a
weekly time budget into a concrete plan: honest resume feedback, skill-gap
analysis, matched roles, a staged learning roadmap, a planning calendar and
progress analytics.

This repository contains the **Week 1 foundation**: a working end-to-end
monorepo with real authentication, a real Neon PostgreSQL schema, deterministic
resume analysis and a fully navigable frontend.

---

## Table of contents

- [What works today](#what-works-today)
- [Tech stack](#tech-stack)
- [Repository layout](#repository-layout)
- [Quick start](#quick-start)
  - [1. Prerequisites](#1-prerequisites)
  - [2. Supabase Auth project](#2-supabase-auth-project)
  - [3. Neon database](#3-neon-database)
  - [4. Backend](#4-backend)
  - [5. Frontend](#5-frontend)
  - [6. Docker Compose](#6-docker-compose)
- [Environment variables](#environment-variables)
- [Available scripts](#available-scripts)
- [Testing](#testing)
- [Continuous integration](#continuous-integration)
- [How features work](#how-features-work)
- [Design decisions](#design-decisions)
- [Known limitations](#known-limitations)
- [Troubleshooting](#troubleshooting)
- [More documentation](#more-documentation)

---

## What works today

| Area | Status | Notes |
| --- | --- | --- |
| Supabase Auth (register, login, logout, password reset) | Working | Real Supabase session; no mock auth. |
| Protected routes | Working | Unauthenticated users are redirected to `/login`. |
| Profile management | Working | Persisted to Neon PostgreSQL via `PATCH /profiles/me`. |
| Resume Analyzer | Working | PDF/DOCX/TXT/MD extraction, ATS scoring, sections, skills, suggestions. |
| Job Matches | Working | Curated sample roles with skill-based match scores (clearly labeled). |
| Skill Gap Analysis | Working | Role catalogue, readiness score, prioritised gaps, learning resources. |
| AI Career Assistant | Working | Uses Groq (OpenAI-compatible API) when configured; otherwise a deterministic guided advisor. |
| Learning Roadmap | Working | Generated stages/tasks; saved to DB when `DATABASE_URL` is set. |
| Calendar | Working | Create, edit, complete and delete events; month + agenda views. |
| Progress Analytics | Working | Resume trend, roadmap completion, activity, skill mix, recommendations. |
| Container images | Working | FastAPI and nginx-served SPA, health checks and a Compose file. |
| Continuous integration | Working | GitHub Actions: lint, tests, build, migrations and Docker images. |
| Responsive UI | Working | Collapsible sidebar, mobile navigation, light/dark/system themes. |

All screens include loading, error and empty states, and every control performs a real
action. There are no placeholder buttons or dead links.

---

## Tech stack

**Frontend**

- React 18 + TypeScript + Vite 8
- React Router 7
- Tailwind CSS 3 with hand-authored shadcn/ui-style Radix primitives
- Axios (typed API client with auth interceptor)
- Supabase JS (session and auth state)
- Recharts, date-fns, lucide-react, sonner
- Vitest + React Testing Library

**Backend**

- FastAPI + Pydantic v2
- SQLAlchemy 2 (async) + asyncpg, with aiosqlite for tests
- Alembic migrations on the async engine
- PyJWT (HS256 secret or Supabase JWKS)
- pypdf / python-docx for resume extraction
- pytest + FastAPI TestClient

**Infrastructure**

- Supabase Auth (identity) and Neon PostgreSQL (application data)
- Alembic migrations in `backend/migrations` (the original SQL file remains
  `backend/db/migrations/0001_initial_schema.sql`)
- Docker images for the API and an nginx-served SPA, plus `docker-compose.yml`
- GitHub Actions CI for lint, tests, the production build, migrations and images

---

## Repository layout

```text
ai-career-compass/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── deps.py            # Auth + DB dependencies
│   │   │   └── v1/                # Versioned routers
│   │   ├── core/                  # Config, JWT security, logging
│   │   ├── data/                  # Curated roles, skills and jobs
│   │   ├── db/                    # Async engine, models, base
│   │   ├── schemas/               # Pydantic request/response models
│   │   ├── services/              # Resume, jobs, skills, roadmap, analytics…
│   │   └── main.py                # App factory, CORS, lifespan, errors
│   ├── db/migrations/             # Neon SQL migration
│   ├── tests/                     # pytest suite (SQLite)
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   ├── pyproject.toml
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── components/            # Layout, UI primitives, shared widgets
│   │   ├── config/navigation.ts   # Single source of truth for nav
│   │   ├── hooks/
│   │   ├── lib/                   # api, supabase, career-api, utils
│   │   ├── pages/                 # All application screens
│   │   ├── providers/             # Auth, profile, theme
│   │   ├── test/                  # Vitest setup + RTL tests
│   │   ├── types/
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── package.json
│   ├── vite.config.ts
│   ├── vitest.config.ts
│   └── .env.example
├── docs/                          # Architecture, API and database notes
├── WEEK1_REPORT.md
├── README.md
└── .gitignore
```

---

## Quick start

### 1. Prerequisites

- **Node.js 22.12+** (developed on Node 24) and npm
- **Python 3.11+** (developed on Python 3.13)
- A **Supabase** project (free tier is fine) for authentication
- A **Neon** project (free tier is fine) for the PostgreSQL database

### 2. Supabase Auth project

1. Create a project at <https://supabase.com>.
2. Open **Project Settings → API** and copy:
   - Project URL
   - `anon` public key
   - `service_role` key (backend only — never expose it to the browser)
3. Use the project's email settings to configure confirmation and password reset.

> Supabase is used **only for identity**. Profiles, resumes, roadmaps and calendar
> events live in Neon. The links between them are UUIDs, not foreign keys.

### 3. Neon database

1. Create a project at <https://neon.tech>.
2. Open **Connect** in the Neon Console and copy the **pooled** connection string
   (the host contains `-pooler`). This becomes `DATABASE_URL`.
3. Also copy the **direct** (non-pooled) string for schema changes; the API does
   not need it, but `psql` and migration tools should use it.
4. Do **not** run schema SQL by hand. After the backend dependencies are
   installed (step 4), apply the Alembic migration with the **direct** URL:
   ```bash
   cd backend
   # PowerShell: $env:ALEMBIC_DATABASE_URL="postgresql://...direct..."
   # bash:       export ALEMBIC_DATABASE_URL="postgresql://...direct..."
   alembic upgrade head
   ```
   It creates:
   - `profiles`, `resumes`, `roadmaps`, `calendar_events`
   - an `updated_at` trigger per table
   - indexes for resume history, roadmap recency and calendar dates
   - the `alembic_version` bookkeeping table

   The original SQL file is still available if you prefer `psql`:
   ```bash
   psql "$DATABASE_URL_UNPOOLED" -f backend/db/migrations/0001_initial_schema.sql
   ```
5. Profiles are created lazily by the API on first access, so no signup trigger is
   needed across the Supabase → Neon boundary.

> Use the **pooled** URL for the running API and the **direct** URL for schema
> changes. The backend rewrites `postgres://` / `postgresql://` to
> `postgresql+asyncpg://`, maps `sslmode` to asyncpg's `ssl`, and removes Neon's
> `channel_binding` parameter (asyncpg negotiates SCRAM itself).

### 4. Backend

From `backend/`:

```powershell
# Windows PowerShell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt

Copy-Item .env.example .env
# Edit .env and fill in SUPABASE_URL, SUPABASE_ANON_KEY,
# SUPABASE_SERVICE_ROLE_KEY and the Neon DATABASE_URL.
# Optional: add GROQ_API_KEY from https://console.groq.com/keys
# to enable model-generated assistant replies.

uvicorn app.main:app --reload --port 8000
```

macOS / Linux:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

Verify:

- API root: <http://localhost:8000/>
- Health: <http://localhost:8000/health>
- Swagger UI: <http://localhost:8000/docs>

A healthy response reports the database, authentication and assistant components.
If `DATABASE_URL` is missing the API still starts; routes that require persistence
return `503` with `code: "database_unavailable"`, while catalogue-only features
(jobs, skill gaps, guided assistant, roadmap previews) keep working.

### 5. Frontend

From `frontend/`:

```powershell
npm install
Copy-Item .env.example .env.local
# Fill in VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY.
# VITE_API_BASE_URL defaults to http://localhost:8000/api/v1.

npm run dev
```

Open <http://localhost:5173>, register an account and confirm your email if your
Supabase project requires it. If Supabase env vars are missing you will see a
clear configuration screen instead of a broken login.

### 6. Docker Compose

Production-style images and a Compose file are included for a one-command local
stack:

```powershell
Copy-Item .env.example .env
# Fill in SUPABASE_URL, SUPABASE_ANON_KEY and DATABASE_URL.

docker compose build
docker compose --profile tools run --rm migrate
docker compose up
```

- Frontend: <http://localhost:8080>
- API: <http://localhost:8000>
- API docs: <http://localhost:8000/docs>

The nginx container serves the SPA with history fallback, proxies `/api/` to the
FastAPI container, and applies cache and security headers. Both images define
health checks; Compose waits for the API before starting the web container.

> `VITE_*` values are inlined at **build** time, so changing `SUPABASE_URL` or
> `SUPABASE_ANON_KEY` requires `docker compose build frontend`.
> The Supabase anon key is public by design; the service-role key is never passed
> to the frontend build.

---

## Environment variables

### Backend (`backend/.env`)

| Variable | Required | Purpose |
| --- | --- | --- |
| `APP_NAME` | No | Display name in health/docs. |
| `ENVIRONMENT` | No | `development` / `production`. |
| `DEBUG` | No | Verbose framework errors. Keep `false` in production. |
| `LOG_LEVEL` | No | Python log level. |
| `CORS_ORIGINS` | No | Comma-separated allowed browser origins. |
| `SUPABASE_URL` | Yes (auth) | Also used to derive the JWKS endpoint. |
| `SUPABASE_ANON_KEY` | Yes | Public key for the project. |
| `SUPABASE_SERVICE_ROLE_KEY` | Optional | Reserved for trusted backend tasks. Never ship to the client. |
| `SUPABASE_JWT_SECRET` | Legacy only | HS256 secret for older Supabase projects. |
| `SUPABASE_JWT_AUDIENCE` | No | Defaults to `authenticated`. |
| `SUPABASE_JWT_ISSUER` | No | Overrides the derived `{SUPABASE_URL}/auth/v1` issuer. |
| `DATABASE_URL` | Yes (persistence) | Neon **pooled** PostgreSQL connection string (`-pooler` host). |
| `DATABASE_URL_UNPOOLED` | No | Neon direct URL for `psql`/migrations. Not read by the API. |
| `ALEMBIC_DATABASE_URL` | No | Overrides the migration URL used by Alembic. Falls back to `DATABASE_URL`. |
| `GROQ_API_KEY` | No | Enables Groq-hosted LLM replies in the assistant. |
| `GROQ_MODEL` | No | Defaults to `openai/gpt-oss-120b`. |
| `GROQ_BASE_URL` | No | Defaults to `https://api.groq.com/openai/v1`. |
| `MAX_RESUME_SIZE_MB` | No | Defaults to `5`. |
| `AUTO_CREATE_TABLES` | No | Local-only shortcut. Use Alembic migrations in real environments. |

### Frontend (`frontend/.env.local`)

| Variable | Required | Purpose |
| --- | --- | --- |
| `VITE_SUPABASE_URL` | Yes | Supabase project URL. |
| `VITE_SUPABASE_ANON_KEY` | Yes | Supabase anon key. |
| `VITE_API_BASE_URL` | No | Defaults to `http://localhost:8000/api/v1`. |

> Never commit `.env`, `.env.local` or any service-role key. Only `.env.example`
> files are tracked.

---

## Available scripts

### Frontend (`frontend/`)

| Command | Description |
| --- | --- |
| `npm run dev` | Start Vite on port 5173. |
| `npm run build` | Type-check and build production assets into `dist/`. |
| `npm run preview` | Serve the production build on port 4173. |
| `npm run typecheck` | `tsc -b` with no emit. |
| `npm run test` | Run Vitest once. |
| `npm run test:watch` | Run Vitest in watch mode. |

### Backend (`backend/`)

| Command | Description |
| --- | --- |
| `uvicorn app.main:app --reload --port 8000` | Development server. |
| `python -m pytest` | Run the backend test suite. |
| `ruff check .` | Lint (Ruff config in `pyproject.toml`). |
| `alembic upgrade head` | Apply pending migrations (`ALEMBIC_DATABASE_URL` or `DATABASE_URL`). |
| `alembic downgrade base` | Roll the schema all the way back. |
| `alembic current` | Show the applied revision. |
| `alembic revision --autogenerate -m "..."` | Draft a new revision from model changes. |

---

## Testing

**Backend** — 31 tests, run against an in-memory SQLite database with signed test
JWTs:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest
```

Coverage includes health/readiness, auth identity, profile ownership, resume
validation and analysis, job filters, skill gaps, assistant modes, roadmap
generate/update/delete, calendar validation and analytics, plus the SQL splitter
used by the initial migration.

**Frontend** — 7 tests with Vitest + React Testing Library:

```powershell
cd frontend
npm run test
```

Coverage includes the landing page, 404 route, protected-route redirect, login
validation, successful sign-in and dashboard rendering, sidebar navigation, and
the profile header.

**Full check before shipping:**

```powershell
cd backend; .\.venv\Scripts\python.exe -m pytest
cd ..\frontend; npm run typecheck; npm run test; npm run build
```

---

## Continuous integration

[`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs on pushes to `main`
and on every pull request:

| Job | Checks |
| --- | --- |
| Backend | `ruff check .` and `pytest` on Python 3.13. |
| Frontend | `npm ci`, type-check, Vitest and the production build on Node 24. |
| Migrations | `upgrade head` → `downgrade base` → `upgrade head` against PostgreSQL 17. |
| Docker | Builds the API and web images without pushing. |

Concurrency cancels superseded runs on the same branch. No workflow requires
secrets, so pull requests from forks are safe to run.

---

## How features work

### Authentication

- The frontend signs users in with Supabase and stores the session.
- Axios attaches `Authorization: Bearer <access_token>` to every API call.
- The backend verifies JWTs with either the legacy HS256 secret or the project's
  JWKS endpoint, validates issuer/audience, and resolves a `CurrentUser`.
- Missing or invalid tokens return `401`. Protected UI routes redirect to `/login`
  and preserve the attempted path.
- Profiles are created lazily in Neon on first access (`GET /profiles/me` and every
  persistence endpoint), because Supabase Auth and Neon are separate databases.

### Resume analysis

- Upload is streamed to the API and size-limited **before** parsing.
- Supported: `.pdf`, `.docx`, `.txt`, `.md`, up to 5 MB.
- Extraction runs in memory; files are not persisted, only the extracted text and
  analysis metadata.
- Scoring uses deterministic ATS heuristics: required sections, contact details,
  keyword coverage against the target role, readability/word count, and skill
  matches. The UI shows strengths, prioritised suggestions and detected skills.
- With a database, each analysis is saved and appears in history and analytics.

### Job recommendations

- Roles come from a curated sample catalogue, clearly disclosed in the UI.
- Match score combines required/preferred skill overlap and level; filters cover
  search, level, remote-only and a skill override.
- If no `skills` query is supplied, the backend uses the signed-in user's profile
  skills (when a database is available).

### Skill gaps and roadmaps

- Skill gap analysis compares a chosen role against your skills and returns a
  readiness score, matched/strength lists, prioritised gaps and curated resources.
- Roadmap generation sequences the highest-value gaps into stages sized around
  your weekly hours. Roadmaps are saved when persistence is available; otherwise a
  clearly marked preview is returned.

### Assistant

- With `GROQ_API_KEY`, the backend asks a Groq-hosted model (OpenAI-compatible
  endpoint) for a structured, practical reply using your target role, skills and
  latest resume score.
- Without a key, a deterministic guided advisor produces a useful, role-aware plan.
- Both modes return `mode: "ai" | "guided"`, suggested follow-ups and a disclaimer.
- The frontend sends prior turns **before** the new message, and the backend caps
  history to the last ten messages.

### Calendar and analytics

- Events are user-scoped with server-side date and time-order validation.
- Analytics aggregates resume scores, roadmap completion, event activity, skill
  categories and profile completion into one dashboard payload.

---

## Design decisions

- **Monorepo, clear boundaries**: the frontend talks to the API through one typed
  client (`src/lib/career-api.ts`); the backend keeps routers thin and logic in
  services.
- **Identity and data split**: Supabase Auth handles sessions; Neon stores all
  application data. The API verifies each JWT and scopes queries by user id, so no
  cross-database foreign key or RLS policy is required.
- **Graceful degradation**: missing Supabase or database configuration produces
  explicit, actionable screens and `503`s instead of crashes. No feature pretends
  to save data when it cannot.
- **No hardcoded secrets**: everything comes from environment variables; only
  examples are committed.
- **Deterministic core**: resume scoring and guided advice are reproducible and
  testable. The LLM is an optional enhancement, not a dependency.
- **Reusable UI**: shared layout, state components (`PageLoader`, `PageError`,
  `EmptyState`), `StatCard`, `ScoreRing`, and shadcn-style primitives keep pages
  consistent.
- **Accessible navigation**: semantic landmarks, labelled controls, keyboard-first
  dialogs and visible focus states.

---

## Known limitations

- **Job listings are curated samples**, not a live job-board integration.
- **Resume files are not stored**; only extracted text and analysis metadata are
  retained when a database is configured.
- **No email delivery in the app**: Supabase handles confirmation and reset emails,
  so those flows depend on your project's email settings.
- **Single-user scope**: API ownership checks isolate users, but there
  are no teams, sharing or admin roles yet.
- **No rate limiting** on API routes; add it at the gateway before production.
- **Assistant quality** depends on the optional Groq key; the guided mode is
  intentionally conservative.
- **Supabase Auth and Neon are separate databases**: deleting a Supabase user does
  not delete their Neon rows. Add a cleanup job or admin endpoint before relying on
  account deletion.
- **Operations**: containers and CI are ready, but there is no managed deployment
  target, error tracking or metrics dashboard yet; structured logs and health
  checks are the current observability surface.

---

## Troubleshooting

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| Login page shows “Authentication is not configured” | Missing `VITE_SUPABASE_URL` / `VITE_SUPABASE_ANON_KEY` | Create `frontend/.env.local` and restart `npm run dev`. |
| API returns `401 invalid authentication token` | Frontend and backend point at different Supabase projects, or session expired | Confirm the same project URL/key pair; sign in again. |
| API returns `503 database_unavailable` | `DATABASE_URL` unset or wrong | Set the Neon pooled connection string in `backend/.env`. |
| `password authentication failed` | Wrong DB password or URL-encoding | Copy the connection string from Neon and URL-encode special characters. |
| `SSL connection has been closed unexpectedly` | Neon suspended idle compute and the pooled connection went stale | `pool_pre_ping` is enabled; retry, and check the Neon project is active. |
| CORS error in the browser | Origin not allowed | Add your frontend origin to `CORS_ORIGINS`. |
| Resume upload rejected | Unsupported extension, empty file or over 5 MB | Use PDF/DOCX/TXT/MD under `MAX_RESUME_SIZE_MB`. |
| Roadmap says “Preview only” | Persistence unavailable | Configure the database; previews still work. |
| Health status is `degraded` | DB or auth not configured | Read the `components` object in `/health`. |

---

## More documentation

- [Architecture](docs/architecture.md)
- [API reference](docs/api.md)
- [Database schema](docs/database.md)
- [Week 1 report](WEEK1_REPORT.md)
- [Week 2 report](WEEK2_REPORT.md)

---

Built as a Week 1 foundation and hardened in Week 2: real auth, real persistence,
real analysis, upgraded tooling, Alembic migrations, container images and CI,
with a clean base for live job feeds and richer AI coaching.
