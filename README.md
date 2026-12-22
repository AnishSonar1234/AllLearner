# AI Career Compass

An AI-assisted career guidance workspace that turns a resume, a target role and a
weekly time budget into a concrete plan: honest resume feedback, skill-gap
analysis, matched roles, a staged learning roadmap, a planning calendar and
progress analytics.

This repository contains a working end-to-end monorepo with first-party
authentication, a real Neon PostgreSQL schema, deterministic resume analysis and a
fully navigable frontend.

---

## Table of contents

- [What works today](#what-works-today)
- [Current architecture](#current-architecture)
- [RAG pipeline](#rag-pipeline)
- [Tech stack](#tech-stack)
- [Repository layout](#repository-layout)
- [Quick start](#quick-start)
  - [1. Prerequisites](#1-prerequisites)
  - [2. Neon database](#2-neon-database)
  - [3. Backend](#3-backend)
  - [4. Frontend](#4-frontend)
  - [5. Docker Compose](#5-docker-compose)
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
| Email/password accounts (register, login, logout, change/reset/delete) | Working | Stored in Neon; Argon2 hashes, API-issued bearer tokens, and `DELETE /auth/me`. |
| Protected routes | Working | Unauthenticated users are redirected to `/login`. |
| Profile management | Working | Persisted to Neon PostgreSQL via `PATCH /profiles/me`. |
| Resume Analyzer | Working | PDF/DOCX/TXT/MD extraction, ATS scoring, sections, skills, suggestions, original file download. |
| Job Finder & Matching | Working | Provider-independent job ingestion (curated, Remotive, Arbeitnow, optional Adzuna/feed), multi-filter search, hybrid scoring + optional Groq analysis. |
| Saved Jobs & Application Tracker | Working | Bookmark roles, track pipeline status (`saved`, `applied`, `interviewing`, `selected`, `rejected`), notes, and interview dates in Neon. |
| Skill Gap Analysis (Week 5) | Working | Role & target-job gap detection classifying `strong`/`intermediate`/`beginner`/`missing` (never infers from resume keywords alone), user-confirmed `skill_assessments`, backend readiness score, and optional Groq AI analysis. |
| AI Career Assistant (RAG) | Working | Full Neon career context, configurable embeddings, `pgvector` + JSON fallback vector store, `[S1]`/`[S2]` citations, SSE streaming, Groq token usage tracking. |
| Conversation History | Working | Neon-backed conversations and messages with auto-title, history hydration, rename, cascade delete, and strict per-user ownership checks. |
| Resume Improvement Assistant | Working | Section-level editing (`rewrite`, `grammar`, `achievement`, `keywords`, `project`) with Groq structured JSON and anti-fabrication guardrails. |
| Personalized Learning Planner & Roadmap (Week 5) | Working | Weekly modules, daily tasks, practical exercises, project milestones, verified `courses` catalog (`docs`/`course`/`youtube`/`tutorial`/`project`), dynamic gap & priority recalculation on topic completion, and versioned roadmap regeneration (plus legacy `/roadmaps`). |
| Calendar | Working | Create, edit, complete, delete, configurable reminders, upcoming reminders banner, and `.ics` export. |
| Progress Analytics | Working | Resume trend, roadmap completion, activity, skill mix, recommendations. |
| Observability | Working | Request IDs, latency headers, global 500 error tracking, `/metrics` (Prometheus with `groq_tokens_total`), `/api/v1/health/metrics`. |
| Container images | Working | FastAPI and nginx-served SPA, health checks and a Compose file. |
| Continuous integration | Working | GitHub Actions: lint, tests, build, migrations and Docker images. |
| Responsive UI | Working | Collapsible sidebar, mobile navigation, light/dark/system themes. |

All screens include loading, error and empty states, and every control performs a real
action. There are no placeholder buttons or dead links.

---

## Current architecture

AI Career Compass is a single-database monorepo where **Neon PostgreSQL** is the sole
primary database for accounts, career records, job matching data, conversation history,
and RAG vector chunks. External API keys (`GROQ_API_KEY`, `EMBEDDING_API_KEY`, job API
keys) remain strictly on the backend.

```mermaid
flowchart TB
  subgraph Client["Frontend (React 18 + TypeScript + Vite)"]
    UI["Pages: Dashboard, Resume, Jobs, Skill Gaps, Roadmap, Calendar, Progress, Assistant"]
    API["Typed API Client (career-api.ts + SSE streaming)"]
    UI --> API
  end

  subgraph Backend["Backend API (FastAPI + SQLAlchemy Async)"]
    Routers["Versioned Routers (/api/v1/*) + JWT Auth Dependency"]

    subgraph CoreServices["Domain Services"]
      AuthSvc["Auth & Profile Service"]
      ResumeSvc["Resume Parser & ATS Analyzer"]
      JobSvc["Job Providers & Hybrid Matching Engine"]
      PlanSvc["Skill Gap, Roadmap, Calendar & Analytics"]
    end

    subgraph AIServices["Week 4–5 AI, RAG & Learning Planner Services"]
      AssistSvc["AI Career Assistant (JSON + SSE)"]
      ImproverSvc["Resume Improvement Assistant"]
      ConvSvc["Conversation Manager (Ownership Scoped)"]
      RagSvc["RAG Pipeline (Chunking, Sync & Grounding)"]
      EmbedSvc["Embedding Provider (OpenAI / Ollama / Local)"]
      VecStore["VectorStore Abstraction (pgvector / json_sql)"]
      PlannerSvc["Week 5 Skill Gap Analyzer & Dynamic Learning Planner"]
      GroqSvc["Reusable GroqService (Streaming, JSON, Retries, Usage)"]
    end

    Routers --> CoreServices
    Routers --> AssistSvc
    Routers --> ImproverSvc
    Routers --> ConvSvc
    Routers --> PlannerSvc
    AssistSvc --> RagSvc
    AssistSvc --> GroqSvc
    ImproverSvc --> GroqSvc
    PlannerSvc --> GroqSvc
    JobSvc --> GroqSvc
    RagSvc --> EmbedSvc
    RagSvc --> VecStore
  end

  subgraph Storage["Single Primary Database (Neon PostgreSQL)"]
    DBCore["users, password_reset_tokens, profiles, resumes, resume_files, roadmaps, calendar_events"]
    DBJobs["jobs, saved_jobs, applications, job_match_results"]
    DBChat["chat_conversations, chat_messages (sources + token usage)"]
    DBVec["rag_document_chunks (embedding vector(256) + embedding_json fallback)"]
    DBPlan["courses (verified), skill_assessments, learning_roadmaps, roadmap_modules, user_progress"]
  end

  subgraph External["External Services (Optional / Backend-Only)"]
    GroqAPI["Groq API (LLM Inference)"]
    EmbedAPI["Embedding API (OpenAI / Ollama)"]
    JobAPIs["Public Job APIs (Remotive, Arbeitnow, Adzuna, Feed)"]
    SMTP["SMTP Server (Password Reset)"]
  end

  API -->|HTTPS / Bearer JWT| Routers
  CoreServices --> DBCore
  JobSvc --> DBJobs
  ConvSvc --> DBChat
  VecStore --> DBVec
  PlannerSvc --> DBPlan
  GroqSvc --> GroqAPI
  EmbedSvc -.->|Optional| EmbedAPI
  JobSvc -.->|Optional| JobAPIs
  AuthSvc -.->|Optional| SMTP
```

### Architectural highlights

- **Strict per-user isolation**: there is no browser-to-database access. Every query in
  FastAPI filters by the verified JWT subject (`user_id == user.id`), and cross-user
  access to resumes, conversations, applications, roadmaps, assessments, or RAG chunks returns `404`.
- **Reusable LLM gateway**: `GroqService` centralizes Groq calls across Job Matching,
  AI Career Assistant, Resume Improver, and the Week 5 Skill Gap Analyzer / Learning Planner
  with timeouts, `429` / `Retry-After` backoff, structured JSON validation, streaming usage
  tracking, and deterministic fallbacks.
- **Deterministic numerical & URL integrity**: readiness scores, skill gap scores, module
  and roadmap progress percentages, priority recalculations, and verified course URLs are
  always computed/resolved strictly by backend logic and `public.courses`—LLM-generated
  scores and unverified course links are never trusted.
- **No extra primary database**: `pgvector` runs inside Neon PostgreSQL when available
  (verified enabled on live Neon), and automatically falls back to `SqlAlchemyJsonVectorStore`
  (`embedding_json`) on the exact same database (and on SQLite in tests).

---

## RAG pipeline

> **Important:** Groq is used strictly for **LLM inference**. Embeddings and vector
> storage are configured independently so the pipeline never assumes Groq provides a
> vector database.

```mermaid
flowchart LR
  subgraph Sources["User-Scoped Career Sources (Neon PostgreSQL)"]
    S1["Profile & Technical Skills"]
    S2["Parsed Resume & ATS Analysis"]
    S3["Skill Gap Analysis"]
    S4["Learning Roadmap Stages"]
    S5["Job Matches, Saved Jobs & Applications"]
    S6["Ephemeral Pasted JD / Selected Job"]
  end

  Chunk["1. Boundary-Aware Chunking (overlap preserved)"]
  Hash["2. SHA-256 Content Hash Diff (incremental sync)"]
  Embed["3. Embedding Provider (auto / openai / ollama / local)"]
  Store["4. VectorStore Upsert (pgvector HNSW or json_sql)"]
  Query["5. User Query Embedding"]
  Search["6. Top-K Cosine Similarity Search (WHERE user_id = :uid)"]
  Prompt["7. Grounded Context Block ([S1], [S2], ...)"]
  Gen["8. Groq Streaming / JSON Generation (or Guided Fallback)"]
  Persist["9. Persist Reply, Sources & Token Usage in chat_messages"]

  S1 & S2 & S3 & S4 & S5 --> Chunk
  Chunk --> Hash --> Embed --> Store
  S6 -.->|Scored in-memory only| Search
  Query --> Search
  Store --> Search
  Search --> Prompt --> Gen --> Persist
```

| Stage | Module | Behavior |
| --- | --- | --- |
| Document collection | `rag_service.py` | Collects only the authenticated user's profile, resume, ATS analysis, skill gaps, roadmap, job matches, saved jobs, and applications. |
| Chunking | `chunk_text()` | Splits text on paragraph/sentence boundaries using `RAG_CHUNK_SIZE` (default `750`) and `RAG_CHUNK_OVERLAP` (default `120`). |
| Incremental sync | `sync_user_rag_index()` | Compares SHA-256 hashes of `model_name:chunk` against stored hashes so unchanged documents are not re-embedded on every message. |
| Embeddings | `embedding_service.py` | Uses `EMBEDDING_PROVIDER` (`openai`, `ollama`, or `auto` with `EMBEDDING_API_KEY`). Falls back to deterministic `LocalHashEmbeddingProvider` (stemming, domain concept expansion, bigrams, char 4-grams, L2 norm, `256` dims). |
| Vector storage | `vector_store.py` | Auto-probes PostgreSQL for `pg_extension = 'vector'` and the `embedding` column. Uses `PgVectorStore` (`<=>` cosine distance + HNSW index) when available, otherwise `SqlAlchemyJsonVectorStore` (`embedding_json` JSONB/JSON). |
| Ephemeral context | `retrieve_career_context()` | Pasted job descriptions are chunked and scored in-memory for the request without polluting persistent user chunks. |
| Grounded generation | `assistant_service.py` | Formats retrieved hits as `[S1]`, `[S2]`, ... inside the system prompt, instructs Groq to cite inline without fabricating facts, returns structured `sources` in JSON/SSE, and persists citations on `chat_messages`. |
| Observability & endpoints | `api/v1/assistant.py` | `GET /assistant/rag/status`, `POST /assistant/rag/reindex`, and `POST /assistant/rag/search` expose backend status, chunk counts, manual reindexing, and direct semantic search testing. |

---

## Tech stack

**Frontend**

- React 18 + TypeScript + Vite 8
- React Router 7
- Tailwind CSS 3 with hand-authored shadcn/ui-style Radix primitives
- Axios (typed API client with a bearer-token interceptor)
- Recharts, date-fns, lucide-react, sonner
- Vitest + React Testing Library

**Backend**

- FastAPI + Pydantic v2
- SQLAlchemy 2 (async) + asyncpg, with aiosqlite for tests
- Alembic migrations on the async engine
- PyJWT (HS256 access tokens) and pwdlib/Argon2 password hashing
- pypdf / python-docx for resume extraction
- pytest + FastAPI TestClient

**Infrastructure**

- Neon PostgreSQL for accounts, sessions metadata, profiles, jobs, conversations, RAG chunks and all application data
- Optional `pgvector` extension on Neon (HNSW cosine index) with automatic SQLAlchemy JSONB fallback (`json_sql`)
- Configurable Groq API for LLM inference and separately configurable embedding provider (`openai` / `ollama` / `local`)
- Alembic migrations in `backend/migrations` (the original SQL files remain
  `backend/db/migrations/`)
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
│   │   ├── core/                  # Config, JWT/password security, logging
│   │   ├── data/                  # Curated roles, skills, jobs, and verified courses catalog
│   │   ├── db/                    # Async engine, models, base
│   │   ├── schemas/               # Pydantic request/response models
│   │   ├── services/              # Auth, resume, jobs, matching, groq, RAG, assistant, improver, planner…
│   │   └── main.py                # App factory, CORS, lifespan, errors
│   ├── db/migrations/             # Authoritative Neon SQL migrations (0001–0006)
│   ├── migrations/                # Alembic revisions (0001–0006, head: 0006_skill_gap_learning_planner)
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
│   │   ├── lib/                   # api, auth, auth-storage, career-api, utils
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
├── WEEK2_REPORT.md
├── WEEK3_REPORT.md
├── WEEK4_REPORT.md
├── WEEK5_REPORT.md
├── RAG_PIPELINE.txt
├── README.md
└── .gitignore
```

---

## Quick start

### 1. Prerequisites

- **Node.js 22.12+** (developed on Node 24) and npm
- **Python 3.11+** (developed on Python 3.13)
- A **Neon** project (free tier is fine) for PostgreSQL and authentication data

### 2. Neon database

1. Create a project at <https://neon.tech>.
2. Open **Connect** in the Neon Console and copy the **pooled** connection string
   (the host contains `-pooler`). This becomes `DATABASE_URL`.
3. Also copy the **direct** (non-pooled) string for schema changes; the API does
   not need it, but `psql` and migration tools should use it.
4. Do **not** run schema SQL by hand. After the backend dependencies are
   installed (step 3), apply the Alembic migrations with the **direct** URL:
   ```bash
   cd backend
   # PowerShell: $env:ALEMBIC_DATABASE_URL="postgresql://...direct..."
   # bash:       export ALEMBIC_DATABASE_URL="postgresql://...direct..."
   alembic upgrade head
   ```
   It creates:
   - `users` and `password_reset_tokens` (first-party accounts)
   - `profiles`, `resumes`, `resume_files`, `roadmaps`, `calendar_events` (with `reminder_minutes`)
   - `jobs`, `saved_jobs`, `applications`, `job_match_results` (Week 3 job finder & hybrid matching)
   - `chat_conversations`, `chat_messages`, `rag_document_chunks` (Week 4 assistant history & RAG, with conditional `pgvector` extension, `vector(256)` column, and HNSW index)
   - `courses`, `skill_assessments`, `learning_roadmaps`, `roadmap_modules`, `user_progress` (Week 5 verified courses, user-confirmed proficiency, versioned AI learning roadmaps, weekly modules & dynamic topic progress)
   - an `updated_at` trigger per table
   - indexes for email lookup, reset-token lookup, resume history, roadmap
     recency and calendar dates
   - the `alembic_version` bookkeeping table

   The SQL files are still available if you prefer `psql`:
   ```bash
   psql "$DATABASE_URL_UNPOOLED" -f backend/db/migrations/0001_initial_schema.sql
   psql "$DATABASE_URL_UNPOOLED" -f backend/db/migrations/0002_auth_users.sql
   psql "$DATABASE_URL_UNPOOLED" -f backend/db/migrations/0003_product_depth.sql
   psql "$DATABASE_URL_UNPOOLED" -f backend/db/migrations/0004_jobs_matching_tracker.sql
   psql "$DATABASE_URL_UNPOOLED" -f backend/db/migrations/0005_ai_assistant_rag.sql
   psql "$DATABASE_URL_UNPOOLED" -f backend/db/migrations/0006_skill_gap_learning_planner.sql
   ```
5. Registration creates each account and its profile in one transaction, so no
   external signup trigger is needed.

> Use the **pooled** URL for the running API and the **direct** URL for schema
> changes. The backend rewrites `postgres://` / `postgresql://` to
> `postgresql+asyncpg://`, maps `sslmode` to asyncpg's `ssl`, and removes Neon's
> `channel_binding` parameter (asyncpg negotiates SCRAM itself).

### 3. Backend

From `backend/`:

```powershell
# Windows PowerShell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt

Copy-Item .env.example .env
# Edit .env and fill in JWT_SECRET and the Neon DATABASE_URL.
# Optional: add GROQ_API_KEY from https://console.groq.com/keys
# to enable model-generated assistant replies.
# Optional: add SMTP_* settings to send password-reset emails.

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

Generate a signing key once per environment:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Verify:

- API root: <http://localhost:8000/>
- Health: <http://localhost:8000/health>
- Metrics (Prometheus): <http://localhost:8000/metrics>
- Swagger UI: <http://localhost:8000/docs>

A healthy response reports the database, authentication and assistant components.
If `DATABASE_URL` is missing the API still starts; routes that require persistence
return `503` with `code: "database_unavailable"`, while catalogue-only features
(jobs, skill gaps, guided assistant, roadmap previews) keep working. Accounts
require a database.

### 4. Frontend

From `frontend/`:

```powershell
npm install
Copy-Item .env.example .env.local
# VITE_API_BASE_URL defaults to http://localhost:8000/api/v1.

npm run dev
```

Open <http://localhost:5173> and register an account. Sessions are stored in the
browser (`localStorage`) and attached to API requests as bearer tokens.

### 5. Docker Compose

Production-style images and a Compose file are included for a one-command local
stack:

```powershell
Copy-Item .env.example .env
# Fill in JWT_SECRET and DATABASE_URL.
# Set FRONTEND_URL if the app is not served at http://localhost:8080.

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

> `VITE_*` values are inlined at **build** time, so changing
> `VITE_API_BASE_URL` requires `docker compose build frontend`.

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
| `FRONTEND_URL` | No | Base URL used in password-reset links. |
| `JWT_SECRET` | Yes (production) | Long random key used to sign access tokens. |
| `JWT_ALGORITHM` | No | Defaults to `HS256`. |
| `JWT_ISSUER` | No | Defaults to `ai-career-compass`. |
| `JWT_AUDIENCE` | No | Defaults to `ai-career-compass`. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | Session lifetime; defaults to 7 days. |
| `PASSWORD_RESET_EXPIRE_MINUTES` | No | Reset-link lifetime; defaults to 30. |
| `EXPOSE_PASSWORD_RESET_TOKEN` | No | Development-only escape hatch. Avoid in production. |
| `SMTP_HOST` | No | Enables password-reset email delivery. |
| `SMTP_PORT` | No | Defaults to `587`. |
| `SMTP_USERNAME` / `SMTP_PASSWORD` | No | SMTP credentials, if the server needs them. |
| `SMTP_FROM` | No | Sender address. |
| `SMTP_USE_TLS` / `SMTP_USE_SSL` | No | Transport security flags. |
| `DATABASE_URL` | Yes (persistence) | Neon **pooled** PostgreSQL connection string (`-pooler` host). |
| `DATABASE_URL_UNPOOLED` | No | Neon direct URL for `psql`/migrations. Not read by the API. |
| `ALEMBIC_DATABASE_URL` | No | Overrides the migration URL used by Alembic. Falls back to `DATABASE_URL`. |
| `GROQ_API_KEY` | No | Enables Groq-hosted LLM replies, job analysis, and resume improvement. |
| `GROQ_MODEL` | No | Defaults to `openai/gpt-oss-120b`. |
| `GROQ_BASE_URL` | No | Defaults to `https://api.groq.com/openai/v1`. |
| `GROQ_TIMEOUT_SECONDS` | No | Request timeout for Groq calls; defaults to `25`. |
| `GROQ_MAX_RETRIES` | No | Retries on `429` / transient `5xx`; defaults to `2`. |
| `EMBEDDING_PROVIDER` | No | RAG embedding provider: `auto` (default), `openai`, `ollama`, or `local`. |
| `EMBEDDING_API_KEY` | No | API key for external embedding providers (independent of Groq). |
| `EMBEDDING_BASE_URL` | No | Custom OpenAI-compatible or Ollama embeddings endpoint. |
| `EMBEDDING_MODEL` | No | Defaults to `text-embedding-3-small`. |
| `EMBEDDING_DIMENSIONS` | No | Vector dimensions; defaults to `256` (matching `vector(256)`). |
| `VECTOR_STORE_BACKEND` | No | `auto` (default, uses `pgvector` when available), `pgvector`, or `json_sql`. |
| `RAG_TOP_K` | No | Number of retrieved chunks per chat turn; defaults to `6`. |
| `RAG_CHUNK_SIZE` / `RAG_CHUNK_OVERLAP` | No | Chunking window/overlap; defaults to `750` / `120`. |
| `LIVE_JOBS_FEED_URL` | No | Optional remote job feed JSON endpoint (defaults to Remotive; blank disables). |
| `LIVE_JOBS_CACHE_SECONDS` | No | In-memory cache TTL for live job feed responses; defaults to `600`. |
| `MAX_RESUME_SIZE_MB` | No | Defaults to `5`. |
| `AUTO_CREATE_TABLES` | No | Local-only shortcut. Use Alembic migrations in real environments. |

### Frontend (`frontend/.env.local`)

| Variable | Required | Purpose |
| --- | --- | --- |
| `VITE_API_BASE_URL` | No | Defaults to `http://localhost:8000/api/v1`. |

> Never commit `.env` or `.env.local`. Only `.env.example` files are tracked.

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
| `python -m scripts.seed_students --count 25` | Wipe all DB data and seed sample student accounts (`student01@example.com`..`student25@example.com` / `StudentPass123!`). |

---

## Testing

**Backend** — run against an isolated SQLite database with real
registration/login flows:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest
```

Coverage includes health/readiness, Prometheus & JSON metrics (including Groq token
usage), registration and login, token validation, password change/reset, account
deletion, profile ownership, resume validation/analysis/download, curated and live
job feeds, hybrid matching & application tracking, skill gaps, Groq resilience
(rate limits, timeouts, invalid JSON, streaming usage), RAG chunking/embeddings/
retrieval/grounding, `pgvector` SQL generation, conversation CRUD & user isolation,
resume improvement anti-fabrication rules, roadmap generate/update/delete, calendar
validation/reminders/`.ics` export and analytics, Week 5 skill classification,
anti-keyword-inference, verified course catalog, dynamic progress updates,
roadmap regeneration, invalid LLM fallbacks, plus the SQL splitter used by
migrations (**80 tests total**).

**Frontend** — **15 tests** with Vitest + React Testing Library:

```powershell
cd frontend
npm run test
```

Coverage includes the landing page, 404 route, protected-route redirect, login
validation, successful sign-in and dashboard rendering, sidebar navigation, the
profile header, assistant streaming, markdown tables, job cards & hybrid match modal,
conversation history sidebar, RAG source citations, Resume Improver tab, Week 5
Skill Gap proficiency confirmation & Dynamic Roadmap topic completion, and job
source / calendar export controls.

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

- Accounts live in the `users` table in Neon. Passwords are stored as salted
  Argon2 hashes; plaintext is never persisted.
- `POST /auth/register` and `POST /auth/login` return a signed HS256 access token
  and the account profile.
- Axios stores the token in `localStorage` and attaches
  `Authorization: Bearer <access_token>` to every API call.
- The backend verifies the signature, issuer, audience and expiry, then resolves a
  `CurrentUser`. Missing or invalid tokens return `401`; protected UI routes
  redirect to `/login` and preserve the attempted path.
- `POST /auth/change-password` requires the current password.
  `POST /auth/forgot-password` creates a single-use, hashed reset token. When SMTP
  is configured the link is emailed; otherwise development environments log it and
  return it so the flow can be completed locally.
- `DELETE /auth/me` permanently deletes the signed-in account and cascades to the
  profile, resumes, resume files, roadmaps, and calendar events.
- Registration also creates the user's profile in the same transaction.

### Resume analysis

- Upload is streamed to the API and size-limited **before** parsing.
- Supported: `.pdf`, `.docx`, `.txt`, `.md`, up to 5 MB.
- Extraction runs in memory; when a database is configured, the analysis metadata,
  extracted text, and original file bytes (`resume_files`) are persisted so users
  can download the original file via `GET /resumes/{id}/download`.
- Scoring uses deterministic ATS heuristics: required sections, contact details,
  keyword coverage against the target role, readability/word count, and skill
  matches. The UI shows strengths, prioritised suggestions and detected skills.
- With a database, each analysis is saved and appears in history and analytics.

### Job recommendations

- Supports both curated sample roles (`source=curated`, default) and an optional
  live remote feed (`source=live`, backed by `LIVE_JOBS_FEED_URL` with TTL caching
  and automatic fallback to curated roles if unreachable).
- Match score combines required/preferred skill overlap and level; filters cover
  search, level, remote-only and a skill override.
- If no `skills` query is supplied, the backend uses the signed-in user's profile
  skills (when a database is available).

### Skill gaps and dynamic learning planner (Week 5)

- `/api/v1/planner/skills/analysis` compares target role or selected `Job` requirements
  against user-confirmed `skill_assessments`, profile skills, and resume keyword signals,
  classifying skills into `strong`, `intermediate`, `beginner`, or `missing`. Resume and
  profile keywords alone are capped at `beginner` (`unverified`) until confirmed via
  `PUT /api/v1/planner/skills/assessments`.
- Verified learning resources (`docs`, `course`, `youtube`, `tutorial`, `project`) are
  seeded into `public.courses` (101 verified HTTPS links on live Neon) and served via
  `GET /api/v1/planner/courses`. AI outputs never invent courses or URLs.
- `POST /api/v1/planner/roadmaps/generate` creates versioned `learning_roadmaps` and
  weekly `roadmap_modules` with daily tasks, practical exercises, project milestones, and
  verified course cards. Completing a topic via `PATCH .../topics/{topic_key}` updates
  `user_progress`, deterministically recalculates progress and readiness score, promotes
  covered skills, adjusts future module priorities, and provides optional contextual tips.
- Legacy `/api/v1/skills/*` and `/api/v1/roadmaps/*` routes remain available for backward
  compatibility.

### Assistant, RAG, and Resume Improver

- Supports both standard JSON (`POST /assistant/chat`) and Server-Sent Events
  streaming (`POST /assistant/chat/stream`) with persisted conversation threads
  (`chat_conversations`, `chat_messages`), auto-titles, rename, delete, and strict
  per-user ownership checks.
- Automatically retrieves top-K career context chunks via the RAG pipeline (profile,
  resume, ATS breakdown, skill gaps, roadmap, job matches, saved jobs, applications,
  and any pasted job description), injects numbered citations (`[S1]`, `[S2]`, ...),
  and returns collapsible `sources` in both JSON and SSE responses.
- With `GROQ_API_KEY`, the backend streams from the configured Groq model via
  `GroqService` and records prompt/completion/total token usage. Without a key (or
  if Groq is unavailable), a deterministic guided advisor covers all core career
  coaching intents with grounded citations.
- The **Resume Improver** tab (`POST /assistant/resume-improve`) rewrites, fixes
  grammar, upgrades achievement bullets, aligns keywords, and polishes project
  descriptions via Groq structured JSON (or guided fallback) while enforcing strict
  anti-fabrication rules—separating verified `added_keywords` from unverified
  `suggested_keywords` and never inventing metrics or experience.

### Calendar and analytics

- Events are user-scoped with server-side date, time-order, and reminder validation.
- Supports configurable `reminder_minutes`, an upcoming reminders endpoint
  (`GET /calendar/reminders`), and standard iCalendar export with `VALARM`
  reminders (`GET /calendar/events/export.ics`).
- Analytics aggregates resume scores, roadmap completion, event activity, skill
  categories and profile completion into one dashboard payload.

### Observability

- Every response includes `X-Request-ID` and `X-Process-Time-Ms`.
- Unhandled server errors are logged with `request_id` and return a structured
  `500` (`code: "internal_error"`).
- `GET /metrics` exposes Prometheus text metrics (`http_requests_total`,
  `http_request_duration_ms_*`, `http_errors_total`, `assistant_replies_total`,
  `process_uptime_seconds`), and `GET /api/v1/health/metrics` returns a JSON
  summary.

---

## Design decisions

- **Monorepo, clear boundaries**: the frontend talks to the API through one typed
  client (`src/lib/career-api.ts`); the backend keeps routers thin and logic in
  services.
- **One database**: Neon stores accounts, reset tokens and all application data.
  Foreign keys (`profiles.id → users.id`, `password_reset_tokens.user_id →
  users.id`) keep ownership consistent and cascade on deletion.
- **First-party authentication**: the API owns password hashing, sessions and
  reset tokens, so no third-party identity provider is required.
- **Graceful degradation**: missing database configuration produces explicit,
  actionable screens and `503`s instead of crashes. No feature pretends to save
  data when it cannot.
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

- **Live job feed** defaults to a public remote feed (`LIVE_JOBS_FEED_URL`) and
  falls back to curated sample roles when offline or unreachable.
- **Resume file storage** stores uploaded files in PostgreSQL (`resume_files`,
  capped by `MAX_RESUME_SIZE_MB`) rather than external object storage.
- **Password-reset email and calendar reminders** — without SMTP settings,
  reset links are available only in development logs/responses, and calendar
  reminders surface in-app and via `.ics` `VALARM` exports rather than push/email
  background jobs.
- **Single-user scope**: API ownership checks isolate users, but there
  are no teams, sharing or admin roles yet.
- **No rate limiting** on API routes; add it at the gateway before production.
- **Assistant quality** depends on the optional Groq key; the guided mode is
  intentionally conservative.
- **Stateless tokens**: signing out discards the client token, but an already
  issued token remains valid until it expires. Shorten
  `ACCESS_TOKEN_EXPIRE_MINUTES` or add a revocation list if needed.
- **Operations**: containers, CI, structured logs, `/metrics`, and health checks
  are in place, while external deployment targets and Playwright browser tests
  remain environment-dependent.

---

## Troubleshooting

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| API fails to start in production | `JWT_SECRET` missing | Set a long random `JWT_SECRET`. |
| Login returns `401` | Wrong email/password or expired token | Sign in again; reset the password if needed. |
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
- [Week 3 report](WEEK3_REPORT.md)
- [Week 4 report](WEEK4_REPORT.md)
- [Week 5 report](WEEK5_REPORT.md)
- [RAG pipeline guide](RAG_PIPELINE.txt)

---

Built progressively across Weeks 1–5: first-party auth and Neon persistence (Week 1),
hardening, Alembic, Docker, CI and streaming (Week 2), hybrid AI job matching and
application tracking (Week 3), RAG-grounded career coaching, persistent
conversations, and anti-fabrication resume improvement (Week 4), and classified
skill gap analysis, verified course planning, and dynamic learning roadmaps (Week 5).
