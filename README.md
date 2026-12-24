# AI Career Compass

> An AI-powered career guidance platform that helps students and job seekers analyze resumes, identify skill gaps, discover relevant opportunities, build personalized learning roadmaps, and manage study schedules — all backed by a single **Neon PostgreSQL** database with **pgvector**.

![AI Career Compass — System Architecture](docs/images/system-architecture.png)

---

## 1. Project Overview

**Problem:** Career preparation is fragmented across disconnected tools (resume checkers, job boards, skill trackers, course lists, and calendars), and generic AI chatbots often hallucinate skills, employers, metrics, or unverified course URLs.

**Solution:** AI Career Compass unifies the entire career workflow around a **deterministic backend core** enhanced by **Groq LLM** (`openai/gpt-oss-120b`) and a **user-isolated RAG pipeline** (`pgvector`). Every score, conflict check, and course URL is validated server-side; every AI feature degrades gracefully to deterministic logic if Groq is unavailable.

**Target Users:** Students, fresh graduates, and early-to-mid-career job seekers preparing for technical and product roles.

**Main Objectives:**
- Truthful resume ATS diagnostics and zero-fabrication bullet rewriting.
- Evidence-based skill gap detection (never inferring proficiency from resume keywords alone).
- Hybrid job matching with saved jobs and application tracking.
- Grounded, cited RAG career coaching (`[S1]`..`[S6]`).
- Dynamic weekly roadmaps linked to verified HTTPS resources and conflict-free AI study scheduling.

---

## 2. Key Features

| Module | Status | Highlights |
| --- | --- | --- |
| **Authentication & Security** | Implemented | Argon2id password hashing, HS256 JWT, password reset flow, strict `user_id` isolation, tiered sliding-window rate limiter (`429`), security headers |
| **Resume Parsing & ATS Analysis** | Implemented | PDF (`pypdf` + `%PDF-` magic-byte check), DOCX (`python-docx` + ZIP header check), TXT/MD; deterministic 0–100 ATS score, sections, keywords, history & original file download |
| **AI Job Recommendations & Tracker** | Implemented | Hybrid scoring (skills + semantic + experience + education + optional Groq analysis); curated catalog (`12` roles) + optional Remotive/Arbeitnow/Adzuna sync; full `saved → applied → interviewing → selected/rejected` tracker |
| **AI Career Assistant & RAG** | Implemented | Grounded chat with SSE streaming, persistent conversation threads, inline `[S1]` citations, Resume Section Improver, guided fallback |
| **Skill Gap Analyzer** | Implemented | Classifies skills as Strong / Intermediate / Beginner / Missing; caps unverified resume keywords at Beginner until user-confirmed |
| **Learning Roadmaps & Verified Courses** | Implemented | Versioned weekly plans with daily tasks, dynamic priority adaptation on completion, and `101` verified free/official HTTPS resources (`docs`, `course`, `youtube`, `tutorial`, `project`) |
| **Smart Calendar & AI Timetable** | Implemented | **FullCalendar v6** (Day, Week, Month, List views), drag/resize rescheduling with `409` overlap checks, Groq-assisted AI Timetable Generator, locked commitments, missed-task recovery, reminders, `.ics` export |
| **Notifications** | Implemented | In-app notification bell for upcoming tasks, missed deadlines, learning milestones, and application status updates |
| **Dashboard & Progress Analytics** | Implemented | Real Neon-backed resume compatibility, recommended jobs, application funnel, interview rate, skill completion %, learning hours, weekly productivity chart, upcoming tasks |
| **Outbound SMTP Emails** | Optional | Requires `SMTP_*` env vars (in-app notifications work without SMTP) |

---

## 3. System Architecture

![AI Career Compass — End-to-End System Architecture](docs/images/system-architecture.png)

- **Frontend (`frontend/`)** — React 18 + TypeScript + Vite SPA communicates strictly with the FastAPI API via a centralized Axios client (`career-api.ts`) and SSE stream parser (`streamAssistantChat`), attaching `Authorization: Bearer <jwt>`.
- **Backend (`backend/`)** — FastAPI routes (`13` routers, `21` services) handle JWT verification, rate limiting, deterministic validation (ATS scoring, skill gaps, overlap detection), and orchestrate optional AI/RAG calls.
- **AI / RAG Layer** — `GroqService` handles retries, timeouts, streaming, and Pydantic schema validation. Embeddings (`local` default or optional `openai`/`ollama`) and vector retrieval (`pgvector` / JSON fallback) are decoupled from Groq.
- **Data Layer** — Single **Neon PostgreSQL** database (`23` tables, rev `0007_smart_calendar_week6`, `pgvector=True`) accessed via async SQLAlchemy with PgBouncer-safe pooling (`statement_cache_size=0`).

See [System Architecture](docs/ARCHITECTURE.md) ([plain text](docs/ARCHITECTURE.txt)) for detailed component diagrams and ER schema.

---

## 4. RAG Pipeline

![AI Career Compass — Retrieval-Augmented Generation Pipeline](docs/images/rag-pipeline.png)

1. **Ingestion & Extraction** — Collects user-scoped records (profile, resume, ATS report, skill gaps/assessments, roadmaps, job matches, saved jobs, applications, upcoming calendar events) plus ephemeral pasted JDs. Extracts text via `pypdf` / `python-docx` / UTF-8.
2. **Chunking & Embeddings** — Splits text at paragraph/sentence boundaries (`750` chars, `120` overlap), computes SHA-256 diffs to skip unchanged chunks, and embeds with `LocalHashEmbeddingProvider` (`hashed-ngram-v1-256`, 256 dims) or optional OpenAI/Ollama.
3. **Vector Storage & Retrieval** — Stores vectors in Neon `public.rag_document_chunks` using native **`pgvector` (`vector(256)` cosine `<=>`)** with a lossless JSONB fallback, strictly filtered by `WHERE user_id = :uid` (`TOP_K = 6`, `min_score = 0.05`).
4. **Generation & Citations** — Constructs a grounded prompt with `[S1]..[S6]` references and last 10 turns, calls Groq (`openai/gpt-oss-120b`, `max_tokens = 1500`), post-processes Markdown/citations cleanly, and falls back deterministically if Groq fails.

> **Important:** Groq is used **only** for LLM inference. Embeddings and vector storage run independently. Cross-encoder reranking and an external third-party career document corpus are not yet implemented.

See [RAG Pipeline](docs/RAG_PIPELINE.md) ([plain text](docs/RAG_PIPELINE.txt)) for sequence diagrams and limitations.

---

## 5. User Workflow

![AI Career Compass — Personalized Career Journey](docs/images/user-workflow.png)

1. Register/login (`Argon2id` + `HS256 JWT`) and land on the live Dashboard.
2. Upload a resume (`PDF/DOCX/TXT/MD`) for parsing, ATS scoring, and skill extraction.
3. Explore **Job Matches** (hybrid scoring + tracker), **AI Assistant** (grounded RAG chat + Resume Improver), and **Skill Gaps** (confirm proficiencies).
4. Generate a personalized **Learning Roadmap** backed by `101` verified courses and auto-schedule it on the **Smart Calendar** via the **AI Timetable Generator**.
5. Complete tasks, recover missed sessions, receive in-app notifications, and monitor progress via real **Analytics** in continuous feedback loops.

See [User Workflow](docs/USER_WORKFLOW.md) ([plain text](docs/USER_WORKFLOW.txt)) for the complete 17-step matrix and sequence diagram.

---

## 6. Technology Stack

| Layer | Technology | Purpose | Where Used |
| --- | --- | --- | --- |
| Frontend UI | React 18, TypeScript, Vite 8, Tailwind CSS | SPA, routing, responsive dark/light UI | `frontend/src/` |
| UI Components | Radix UI, Lucide Icons, Sonner, Recharts | Accessible dialogs, menus, charts, toasts | `frontend/src/components/`, `pages/` |
| Calendar | FullCalendar v6 (`daygrid`, `timegrid`, `list`, `interaction`) | Day/Week/Month/List smart calendar & drag-and-drop | `frontend/src/pages/calendar-page.tsx` |
| Backend API | Python 3.13, FastAPI, Pydantic v2, Uvicorn | Async REST/SSE API, validation, middleware | `backend/app/` |
| Database & ORM | Neon PostgreSQL, SQLAlchemy 2.0 (`asyncpg`), Alembic | Primary DB, pooling, migrations (`0001..0007`) | `backend/app/db/`, `backend/migrations/` |
| AI / LLM | Groq API (`openai/gpt-oss-120b`) | Grounded chat, resume rewriting, roadmaps, timetable | `backend/app/services/groq_service.py` |
| Embeddings & Vector Store | `hashed-ngram-v1-256` (or OpenAI/Ollama), Neon `pgvector` | Semantic retrieval with JSONB fallback | `backend/app/services/embedding_service.py`, `vector_store.py` |
| Resume Parsing | `pypdf`, `python-docx` | PDF/DOCX text extraction + magic-byte checks | `backend/app/services/resume_service.py` |
| Security | `pwdlib[argon2]`, `PyJWT`, `RateLimitMiddleware` | Password hashing, JWT auth, rate limiting | `backend/app/core/` |
| Testing | `pytest`, `ruff`, `vitest`, Testing Library | Backend/frontend unit, API, E2E & security tests | `backend/tests/`, `frontend/src/test/` |
| Deployment | Vercel, Render / Railway, Docker Compose, GitHub Actions | Managed cloud configs & CI pipeline | `frontend/vercel.json`, `render.yaml`, `backend/railway.json` |

---

## 7. Project Structure

```text
ai-career-compass/
├── backend/                  # FastAPI API, services, SQLAlchemy models, Alembic (0001..0007), tests
│   ├── app/api/v1/           # 13 REST/SSE routers
│   ├── app/core/             # Config, JSON logging, metrics, rate limiter, security
│   ├── app/db/               # ORM models (22), async pooling, SQL splitter
│   ├── app/services/         # 21 domain services (RAG, Groq, planner, timetable, analytics)
│   ├── db/migrations/        # Authoritative PostgreSQL DDL
│   └── tests/                # 88 pytest tests
├── frontend/                 # React 18 + TypeScript + Vite SPA
│   ├── src/pages/            # Landing, Auth, Dashboard, Resume, Jobs, Assistant, Skill Gap, Roadmap, Calendar, Progress, Settings
│   ├── src/components/       # Layout, NotificationBell, Radix primitives
│   ├── src/lib/              # Centralized Axios & SSE API client
│   └── src/test/             # 17 Vitest tests
├── docs/
│   ├── images/               # system-architecture.{svg,png}, rag-pipeline.{svg,png}, user-workflow.{svg,png}
│   ├── diagrams/             # Editable Mermaid sources (*.mmd)
│   ├── ARCHITECTURE.md/.txt  # System architecture & ER diagram
│   ├── RAG_PIPELINE.md/.txt  # Detailed RAG pipeline documentation
│   ├── USER_WORKFLOW.md/.txt # End-to-end user journey
│   ├── TESTING_RESULTS.md/.txt
│   ├── EVALS.md/.txt         # Reproducible AI/RAG evaluation report
│   ├── KNOWN_ISSUES.md       # Open advisories & limitations
│   ├── PROJECT_STRUCTURE.md
│   ├── FINAL_AUDIT_REPORT.md
│   ├── api.md · database.md · deployment.md
├── render.yaml               # Render Blueprint
├── docker-compose.yml        # Local Docker stack
└── .env.example              # Safe environment template (no secrets)
```

---

## 8. Installation and Setup

### Prerequisites
- **Python 3.11+** (tested on `3.13`)
- **Node.js 20+** (tested on `24`) and `npm`
- **Neon PostgreSQL** database URL (pooled + direct for migrations)
- Optional: **Groq API key** for LLM-powered responses

### 1. Clone the repository
```bash
git clone https://github.com/AnishSonar1234/AllLearner.git
cd AllLearner/ai-career-compass
```

### 2. Backend setup
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements-dev.txt
cp .env.example .env   # Fill in DATABASE_URL, JWT_SECRET, optional GROQ_API_KEY
alembic upgrade head   # Apply migrations 0001..0007_smart_calendar_week6
uvicorn app.main:app --reload --port 8000
```
API docs: `http://localhost:8000/docs` · Health: `http://localhost:8000/health/ready`

### 3. Frontend setup
```bash
cd frontend
npm ci
cp .env.example .env.local   # VITE_API_BASE_URL=http://localhost:8000/api/v1
npm run dev
```
App runs at `http://localhost:5173`.

---

## 9. Environment Variables

Configure via `.env` (backend) and `.env.local` (frontend) — **never commit real secrets**.

| Variable | Required | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | Yes | Neon **pooled** PostgreSQL URL (auto-normalized to `postgresql+asyncpg://`) |
| `ALEMBIC_DATABASE_URL` | Migrations | Neon **direct** (unpooled) PostgreSQL URL |
| `JWT_SECRET` | Prod | Long random secret for HS256 JWT signing |
| `CORS_ORIGINS` | Yes | Comma-separated allowed frontend origins |
| `FRONTEND_URL` | Yes | Public SPA URL (used in password reset links) |
| `GROQ_API_KEY` | Optional | Enables Groq LLM (`openai/gpt-oss-120b`); guided fallback if unset |
| `GROQ_MODEL` | Optional | Defaults to `openai/gpt-oss-120b` |
| `EMBEDDING_PROVIDER` | Optional | `auto` (default), `local`, `openai`, or `ollama` |
| `EMBEDDING_API_KEY` / `EMBEDDING_BASE_URL` | Optional | Only needed for external embeddings |
| `VECTOR_STORE_BACKEND` | Optional | `auto` (prefers `pgvector`), `pgvector`, or `json_sql` |
| `DB_POOL_SIZE` / `DB_MAX_OVERFLOW` / `DB_STATEMENT_CACHE_SIZE` | Optional | Defaults `5` / `5` / `0` (PgBouncer safe) |
| `RATE_LIMIT_ENABLED` | Optional | Defaults `true` (per-IP sliding window) |
| `LOG_JSON` | Optional | Structured JSON logs (`true` in production) |
| `SMTP_HOST`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM` | Optional | Outbound password-reset emails |
| `VITE_API_BASE_URL` | Frontend | Backend API base URL (e.g., `http://localhost:8000/api/v1`) |

See [`.env.example`](.env.example), [`backend/.env.example`](backend/.env.example), and [`frontend/.env.example`](frontend/.env.example).

---

## 10. Testing and Evaluation

```bash
# Backend tests & lint
.\backend\.venv\Scripts\python.exe -m pytest backend\tests
.\backend\.venv\Scripts\python.exe -m ruff check backend

# Frontend typecheck, tests & production build
cd frontend
npm run typecheck
npm run test
npm run build
```

**Latest Verified Results (2026-12-24):**
- Backend `pytest`: **88 / 88 passed** · `ruff`: **0 errors**
- Frontend `vitest`: **17 / 17 passed** · `tsc -b`: **0 errors** · `vite build`: **passed**
- Live Neon DB: **connected** (`0007_smart_calendar_week6`, `pgvector=True`, `23` tables, `101` courses, `12` jobs)
- Live Groq API: **connected** (`openai/gpt-oss-120b`, `2.03s`, `114` tokens)
- Offline RAG Retrieval (`8` docs, `8` queries, `hashed-ngram-v1-256`): **Precision@1 = 0.625**, **Recall@3 = 0.875**, **MRR = 0.729**, **3.07 ms** avg latency
- Resume Extraction (`3` synthetic personas): **Contact accuracy = 1.000 (9/9)**, **Skill recall = 1.000 (18/18)**, **ATS determinism = 1.000 (3/3)**

Full details: [Testing Results](docs/TESTING_RESULTS.md) · [AI & RAG Evaluations](docs/EVALS.md) · [Live Student-Perspective LLM Eval](LLM_EVAL_REPORT.md)

---

## 11. Documentation Index

| Document | Formats | Description |
| --- | --- | --- |
| System Architecture | [MD](docs/ARCHITECTURE.md) · [TXT](docs/ARCHITECTURE.txt) · [MMD](docs/diagrams/system-architecture.mmd) | Layers, diagrams, ER schema, module design |
| RAG Pipeline | [MD](docs/RAG_PIPELINE.md) · [TXT](docs/RAG_PIPELINE.txt) · [MMD](docs/diagrams/rag-pipeline.mmd) | Ingestion → embeddings → `pgvector` → Groq |
| User Workflow | [MD](docs/USER_WORKFLOW.md) · [TXT](docs/USER_WORKFLOW.txt) · [MMD](docs/diagrams/user-workflow.mmd) | 17-step journey, sequence diagram, feedback loops |
| Testing Results | [MD](docs/TESTING_RESULTS.md) · [TXT](docs/TESTING_RESULTS.txt) | Test execution matrix & security checks |
| AI & RAG Evaluations | [MD](docs/EVALS.md) · [TXT](docs/EVALS.txt) | Measured metrics, methodology & limitations |
| API Reference | [MD](docs/api.md) | All `/api/v1/*` endpoints & contracts |
| Database Schema | [MD](docs/database.md) | Tables, indexes, constraints & queries |
| Deployment Guide | [MD](docs/deployment.md) | Vercel + Render/Railway + Neon runbook |
| Known Issues | [MD](docs/KNOWN_ISSUES.md) | Open advisories & technical limitations |
| Project Structure | [MD](docs/PROJECT_STRUCTURE.md) | Annotated repository tree |
| Final Audit Report | [MD](docs/FINAL_AUDIT_REPORT.md) | Full audit summary & fixes applied |

Weekly milestone reports: [Week 1](WEEK1_REPORT.md) · [Week 2](WEEK2_REPORT.md) · [Week 3](WEEK3_REPORT.md) · [Week 4](WEEK4_REPORT.md) · [Week 5](WEEK5_REPORT.md) · [Final Week 6](FINAL_REPORT.md)

---

## 12. Deployment

- **Frontend:** Vercel using [`frontend/vercel.json`](frontend/vercel.json) (Root Directory: `frontend`, set `VITE_API_BASE_URL`).
- **Backend:** Render Blueprint ([`render.yaml`](render.yaml)) or Railway ([`backend/railway.json`](backend/railway.json)) with `preDeployCommand: alembic upgrade head` and health check `/health/live`.
- **Database:** Existing **Neon PostgreSQL** instance (already migrated to `0007_smart_calendar_week6`).

Step-by-step guide: [docs/deployment.md](docs/deployment.md).

---

## 13. Future Improvements

- Switch `EMBEDDING_PROVIDER` from `local` to a neural embedding model (`openai` / `ollama`) and add a cross-encoder reranker stage.
- Move rate limiting from in-process memory to Redis for multi-replica deployments.
- Add an optional OCR fallback for scanned/image-only PDF resumes.
- Curate a labeled `(profile, job)` dataset to benchmark job recommendation nDCG / Precision@K.
- Add automated Playwright browser visual regression tests and continuous CI LLM-judge evaluations.

---

## 14. Author & Repository

- **GitHub Repository:** [AnishSonar1234/AllLearner](https://github.com/AnishSonar1234/AllLearner)
