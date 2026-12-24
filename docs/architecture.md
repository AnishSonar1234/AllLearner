# AI Career Compass — System Architecture

## A. Project Overview

**AI Career Compass** is a full-stack, AI-powered career planning platform designed for students, fresh graduates, and early-to-mid-career job seekers.

**Problems it solves:**
- Fragmented career preparation (separate tools for resume review, job search, skill tracking, learning plans, and scheduling).
- Generic, ungrounded AI career advice that hallucinates skills, employers, metrics, or unverified course URLs.
- Poor visibility into how resume updates, skill gaps, study schedules, and job applications connect.

**Main user types and use cases:**
- **Students / Freshers:** Upload resume for ATS diagnostics, verify missing skills truthfully (never guessed from keywords alone), follow a weekly learning roadmap with verified free resources, and schedule study blocks around exams.
- **Active Job Seekers:** Discover hybrid-matched roles (curated + Remotive/Arbeitnow/Adzuna feeds), track applications (`saved → applied → interviewing → selected/rejected`), rewrite resume bullets without fabrication, and monitor interview progress.

**Core features:**
- Email/password authentication (Argon2id + HS256 JWT + password reset flow).
- Resume upload, extraction (`pypdf`, `python-docx`, UTF-8/Latin-1 text/markdown), magic-byte validation, and deterministic ATS scoring.
- Hybrid job discovery & matching (skill overlap + semantic + experience + education + optional Groq analysis) + application tracker.
- Grounded AI Career Assistant with SSE streaming, persistent conversation history, RAG citations (`[S1]`, `[S2]`), and Resume Section Improver.
- Classified Skill Gap Analyzer (user-confirmed proficiency levels; resume keywords capped at unverified `beginner`), verified course catalog (`101` seeded HTTPS resources), and dynamic learning roadmaps.
- Smart Calendar (**FullCalendar v6**: Day, Week, Month, List views), drag-and-drop rescheduling, **AI Timetable Generator** (Groq suggestions + deterministic overlap validation), missed-task recovery, and study preferences.
- In-app notifications (upcoming tasks, missed deadlines, learning milestones, application updates).
- Integrated Dashboard & Progress Analytics backed by live Neon PostgreSQL queries.

---

## B. Technology Architecture

| Layer | Technology | Responsibility |
| --- | --- | --- |
| Frontend | React 18, TypeScript, Vite 8, Tailwind CSS, Radix UI, FullCalendar v6, Recharts | SPA rendering, routing, auth session, interactive calendar, charts, API calls |
| Backend | Python 3.13, FastAPI, Pydantic v2, Uvicorn | REST/SSE API, JWT verification, rate limiting, business logic, deterministic validation |
| Database | Neon PostgreSQL (pooled + direct URLs) | Single primary database for accounts, profiles, resumes, jobs, roadmaps, calendar, notifications, and RAG vectors |
| ORM / Migrations | SQLAlchemy 2.0 (asyncpg / aiosqlite for tests), Alembic | Async database access, pooling (`statement_cache_size=0`), idempotent migrations (`0001`–`0007`) |
| LLM | Groq API (`openai/gpt-oss-120b` via OpenAI-compatible HTTP) | Optional grounded chat, resume section rewriting, job match analysis, skill analysis, roadmap & timetable planning (deterministic fallback on failure) |
| Embeddings | `LocalHashEmbeddingProvider` (`hashed-ngram-v1-256`, default) or OpenAI/Ollama | Independent of Groq; generates L2-normalized dense vectors (256 dims default) |
| Vector Storage | Neon `pgvector` (`vector(256)` cosine `<=>`) with `SqlAlchemyJsonVectorStore` fallback | User-isolated semantic storage in `public.rag_document_chunks` inside the same primary DB |
| Resume Processing | `pypdf` (PDF), `python-docx` (DOCX), native UTF-8/Latin-1 (TXT/MD) | Header magic-byte validation + text extraction *(note: uses `pypdf`, not PyMuPDF)* |
| Job Data Sources | Curated catalog (`12` seeded roles) + optional Remotive, Arbeitnow, Adzuna, custom feed | Provider abstraction with deduplication and failure resilience |
| Auth & Security | `pwdlib[argon2]`, `PyJWT` (HS256), `RateLimitMiddleware`, security headers | First-party auth stored in Neon; strict `user_id` ownership checks on every private resource |
| Deployment | Vercel (`frontend/vercel.json`), Render (`render.yaml`) / Railway (`backend/railway.json`), Docker | Managed SPA + API containers connected to existing Neon PostgreSQL |

---

## C. System Architecture Diagrams

### 1. High-Level System Architecture

```mermaid
flowchart LR
  User[Browser / Student] -->|HTTPS| FE[React + TypeScript SPA - Vercel]
  FE -->|Axios / SSE + Bearer JWT| API[FastAPI Backend - Render / Railway]
  API -->|asyncpg + SQLAlchemy| DB[(Neon PostgreSQL + pgvector)]
  API -->|Optional HTTPS| GROQ[Groq LLM API]
  API -->|Optional HTTPS| EMB[OpenAI / Ollama Embeddings]
  API -->|Optional HTTPS| JOBS[Remotive / Arbeitnow / Adzuna]
  API -->|Optional SMTP| SMTP[Email Server]
```

### 2. Frontend-to-Backend Request Flow

```mermaid
sequenceDiagram
  participant UI as React Page
  participant Client as career-api.ts / api.ts
  participant MW as Middleware (RequestID / RateLimit / GZip / CORS)
  participant Router as FastAPI Router (/api/v1/*)
  participant Auth as JWT Verification (get_current_user)
  participant Svc as Domain Service
  participant DB as Neon PostgreSQL

  UI->>Client: Call typed API function
  Client->>MW: HTTP request + Authorization: Bearer JWT
  MW->>Router: Allowed (within rate limit)
  Router->>Auth: Decode & verify HS256 JWT
  Auth-->>Router: AuthenticatedUser(id, email)
  Router->>Svc: Invoke business logic scoped to user.id
  Svc->>DB: Async SQLAlchemy query
  DB-->>Svc: Rows
  Svc-->>Router: Validated Pydantic response
  Router-->>Client: JSON / SSE + X-Request-ID + security headers
  Client-->>UI: Render state (or clear session on 401)
```

### 3. Database Interaction Architecture

```mermaid
flowchart TD
  SVC[Backend Services] --> SESS[AsyncSession - session.py]
  SESS --> POOL[SQLAlchemy Pool: size=5, overflow=5, recycle=1800, statement_cache_size=0]
  POOL -->|DATABASE_URL pooled| NEON[(Neon PostgreSQL)]
  ALEMBIC[Alembic Migrations 0001..0007] -->|NullPool + ALEMBIC_DATABASE_URL direct| NEON
```

### 4. AI & RAG Service Integration

```mermaid
flowchart LR
  CHAT[Assistant / Improver / Planner / Timetable / Jobs] --> GS[GroqService]
  GS -->|Retry + Timeout + Pydantic Validation| GROQ[Groq API]
  GS -.->|On Missing Key / 429 / Timeout / Invalid JSON| FB[Deterministic Fallback]
  CHAT --> RAG[rag_service.py]
  RAG --> EPROV[EmbeddingProvider: local / openai / ollama]
  RAG --> VS[VectorStore: pgvector / json_sql]
  VS --> CHUNKS[(rag_document_chunks)]
```

### 5. Deployment Architecture

```mermaid
flowchart TB
  subgraph Edge
    VC[Vercel: frontend/dist + vercel.json]
  end
  subgraph Compute
    RN[Render Web Service: render.yaml / Railway: railway.json]
  end
  subgraph Data
    PG[(Existing Neon PostgreSQL + pgvector)]
  end
  subgraph External
    GQ[Groq Cloud API]
    JF[Public Job APIs]
  end
  VC -->|VITE_API_BASE_URL HTTPS + CORS| RN
  RN -->|DATABASE_URL pooled| PG
  RN -->|preDeployCommand: alembic upgrade head| PG
  RN -->|GROQ_API_KEY| GQ
  RN -->|Optional| JF
```

---

## D. Backend Architecture

**Folder structure (`backend/app/`):**
- `api/v1/`: `analytics.py`, `applications.py`, `assistant.py`, `auth.py`, `calendar.py`, `health.py`, `jobs.py`, `notifications.py`, `planner.py`, `profiles.py`, `resumes.py`, `roadmaps.py`, `skills.py`, `router.py`.
- `core/`: `config.py` (typed Pydantic settings + Neon URL normalization), `logging.py` (request context + JSON logs + security headers), `metrics.py` (Prometheus + JSON snapshot), `rate_limit.py` (sliding-window per-IP limiter), `security.py` (Argon2id + HS256 JWT).
- `db/`: `base.py`, `models.py` (22 ORM models), `session.py` (async engine + pooling + health check), `sql.py` (migration SQL splitter).
- `schemas/`: Pydantic request/response contracts mirroring every router.
- `services/`: `analytics_service.py`, `application_service.py`, `assistant_service.py`, `auth_service.py`, `conversation_service.py`, `email_service.py`, `embedding_service.py`, `groq_service.py`, `job_matching_service.py`, `job_providers.py`, `job_service.py`, `notification_service.py`, `profile_service.py`, `rag_service.py`, `resume_improver_service.py`, `resume_service.py`, `roadmap_service.py`, `skill_planner_service.py`, `skill_service.py`, `timetable_service.py`, `vector_store.py`.
- `data/`: `courses_catalog.py` (`101` verified resources), `jobs_catalog.py`, `skills_catalog.py`.

**Authentication & authorization flow:**
- `POST /auth/register` hashes passwords with Argon2id (`pwdlib`), creates `users` + `profiles` rows in one transaction, returns HS256 JWT (`iss`, `aud`, `iat`, `exp`, `jti`, `sub`).
- Protected endpoints depend on `CurrentUser` (`get_current_user`). Every private SQL query filters by `user_id == user.id`; cross-user access returns `404`.

**Error handling:**
- `DatabaseUnavailableError` → `503 database_unavailable`.
- Rate limit exceeded → `429 rate_limit_exceeded` with `Retry-After`.
- Unhandled exceptions → logged with `request_id`, generic `500 internal_error` (never leaks stack traces).
- AI failures → caught and degraded to deterministic guidance/fallbacks.

---

## E. Frontend Architecture

**Pages & routes (`frontend/src/App.tsx`):**
- Public: `/`, `/login`, `/register`, `/forgot-password`, `/reset-password`.
- Protected (`/app/*` inside `ProtectedRoute` + `AppShell`):
  - `/app/dashboard` (`DashboardPage`)
  - `/app/resume` (`ResumePage`)
  - `/app/jobs` (`JobsPage`)
  - `/app/assistant` (`AssistantPage`)
  - `/app/skill-gap` (`SkillGapPage`)
  - `/app/roadmap` (`RoadmapPage`)
  - `/app/calendar` (`CalendarPage` — FullCalendar v6)
  - `/app/progress` (`ProgressPage`)
  - `/app/settings` (`SettingsPage`)
- Fallback: `*` (`NotFoundPage`).

**Shared components & state:**
- `AuthProvider`: manages JWT session in `localStorage`, revalidates via `GET /auth/me`, clears session on `401` (`AUTH_EXPIRED_EVENT`).
- `ProfileProvider`: fetches and shares `GET /profiles/me` across workspace pages.
- `ThemeProvider`: light / dark / system theme persistence.
- `NotificationBell`: header dropdown synced with `/api/v1/notifications`.
- `api.ts` + `career-api.ts`: single centralized Axios client + SSE stream parser (`streamAssistantChat`).

---

## F. Database Architecture

**Live Neon PostgreSQL (`23` tables including `alembic_version`, revision `0007_smart_calendar_week6`):**

| Table | Purpose | Key FK / Unique / Indexes |
| --- | --- | --- |
| `users` | Auth accounts & Argon2id hashes | UK `email` |
| `password_reset_tokens` | Single-use hashed reset tokens | FK `users.id`, UK `token_hash` |
| `profiles` | Candidate profile & skills JSONB | PK/FK `users.id` |
| `resumes` | Resume text, ATS score, analysis JSONB | FK `profiles.id`, idx `(user_id, created_at)` |
| `resume_files` | Original uploaded binary file (`BYTEA`) | PK/FK `resumes.id` |
| `roadmaps` | Legacy Week 1–4 roadmaps | FK `profiles.id`, idx `(user_id, updated_at)` |
| `calendar_events` | Events, deadlines, AI schedule blocks | FK `profiles.id`, `learning_roadmaps.id`, `roadmap_modules.id`, idx `(user_id, event_date, status)` |
| `user_preferences` | Timezone, study window, reminders | PK/FK `profiles.id` |
| `study_sessions` | Linked study blocks & actual hours | FK `profiles.id`, `calendar_events.id`, `learning_roadmaps.id`, idx `(user_id, status, session_date)` |
| `notifications` | In-app alerts & milestones | FK `profiles.id`, UK `(user_id, dedupe_key)`, idx `(user_id, is_read, created_at)` |
| `jobs` | Curated & synced external job listings | UK `(source, external_id)`, idx `(source, posted_at)`, `(work_mode, experience_level)` |
| `saved_jobs` | User-bookmarked jobs | FK `profiles.id`, `jobs.id`, UK `(user_id, job_id)` |
| `applications` | Job tracker statuses & interview dates | FK `profiles.id`, `jobs.id`, UK `(user_id, job_id)`, idx `(user_id, status)` |
| `job_match_results` | Cached hybrid match scores & AI analysis | FK `profiles.id`, `jobs.id`, `resumes.id`, UK `(user_id, job_id)` |
| `chat_conversations` | Persistent AI chat threads | FK `profiles.id`, idx `(user_id, last_message_at)` |
| `chat_messages` | Chat messages, citations & token counts | FK `chat_conversations.id`, `profiles.id` |
| `rag_document_chunks` | Chunked career docs + `embedding_json` + `vector(256)` | FK `profiles.id`, UK `(user_id, source_type, source_id, chunk_index)` |
| `courses` | Verified resource catalog (`101` rows) | UK `url`, idx `skill`, `resource_type`, `difficulty` |
| `skill_assessments` | User-confirmed skill proficiency | FK `profiles.id`, UK `(user_id, skill)` |
| `learning_roadmaps` | Week 5 versioned learning plans | FK `profiles.id`, `jobs.id`, idx `(user_id, is_active, updated_at)` |
| `roadmap_modules` | Ordered weekly modules & daily tasks | FK `learning_roadmaps.id`, `profiles.id`, UK `(roadmap_id, order_index)` |
| `user_progress` | Granular topic completion & hours | FK `profiles.id`, `learning_roadmaps.id`, `roadmap_modules.id`, UK `(user_id, module_id, topic_key)` |
| `alembic_version` | Schema migration tracker | `0007_smart_calendar_week6` |

```mermaid
erDiagram
  users ||--|| profiles : "id"
  users ||--o{ password_reset_tokens : "user_id"
  profiles ||--o{ resumes : "user_id"
  resumes ||--o| resume_files : "resume_id"
  profiles ||--o{ roadmaps : "user_id"
  profiles ||--o{ calendar_events : "user_id"
  profiles ||--o| user_preferences : "user_id"
  profiles ||--o{ study_sessions : "user_id"
  calendar_events ||--o{ study_sessions : "calendar_event_id"
  profiles ||--o{ notifications : "user_id"
  profiles ||--o{ saved_jobs : "user_id"
  profiles ||--o{ applications : "user_id"
  profiles ||--o{ job_match_results : "user_id"
  jobs ||--o{ saved_jobs : "job_id"
  jobs ||--o{ applications : "job_id"
  jobs ||--o{ job_match_results : "job_id"
  profiles ||--o{ chat_conversations : "user_id"
  chat_conversations ||--o{ chat_messages : "conversation_id"
  profiles ||--o{ rag_document_chunks : "user_id"
  profiles ||--o{ skill_assessments : "user_id"
  profiles ||--o{ learning_roadmaps : "user_id"
  learning_roadmaps ||--o{ roadmap_modules : "roadmap_id"
  roadmap_modules ||--o{ user_progress : "module_id"
```

**Migration strategy:** Authoritative PostgreSQL DDL lives in `backend/db/migrations/0001..0007.sql` and is executed transactionally by Alembic revisions in `backend/migrations/versions/` using `NullPool` and `ALEMBIC_DATABASE_URL` (direct Neon connection).
