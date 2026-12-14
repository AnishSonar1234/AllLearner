# Week 3 Report — AI Job Finder and Recommendation Engine

**Scope:** Provider-independent job integration, advanced job search, hybrid AI job matching engine, reusable Groq integration, Neon PostgreSQL schema & migrations, application tracker, React + TypeScript UI, and automated tests.

**Status:** Core implementation complete and verified offline; live Neon migration execution and live network calls to external job APIs / Groq require a network-enabled environment.

---

## 1. Executive Summary

Week 3 builds the **AI Job Finder, Hybrid Matching Engine, and Application Tracker** on top of the existing FastAPI, SQLAlchemy/Neon PostgreSQL, Groq, and React + TypeScript architecture without introducing another database or altering existing features.

Key highlights:
- **Provider-independent job ingestion** (`backend/app/services/job_providers.py`) supporting curated sample roles, Remotive, Arbeitnow, optional Adzuna, and generic JSON job feeds without unauthorized scraping.
- **Full-featured job search** (`GET /api/v1/jobs`, `GET /api/v1/jobs/recommendations`) with role, company, location, work mode (`remote` / `hybrid` / `onsite`), experience level, skills filter, sorting, and pagination.
- **Hybrid AI matching engine** (`backend/app/services/job_matching_service.py`) combining deterministic rule-based skill scoring (55%), TF-IDF/bigram semantic similarity over resume & responsibilities (20%), experience compatibility (15%), education compatibility (10%), and optional **Groq LLM** contextual explanations persisted in `job_match_results`.
- **Reusable Groq service** (`backend/app/services/groq_service.py`) reading `GROQ_API_KEY` and `GROQ_MODEL` from environment settings, enforcing timeouts, exponential backoff retries on `429`/transient `5xx`, structured JSON output validation against Pydantic schemas, and zero API key exposure to the frontend. Also reused by `assistant_service.py`.
- **Neon PostgreSQL tables & Alembic migration** (`0004_jobs_matching_tracker`): `jobs`, `saved_jobs`, `applications`, and `job_match_results` with foreign keys, indexes, `(source, external_id)` deduplication, and strict per-user isolation.
- **Frontend UI** (`frontend/src/pages/jobs-page.tsx`) with multi-filter discovery, pagination, sorting, Job Details & Hybrid AI Match Breakdown dialog, Saved Jobs tab, and Application Tracker tab.

---

## 2. Deliverables Checklist

| Deliverable | Status | Implementation |
| --- | --- | --- |
| 1. Working job search | Complete | `GET /api/v1/jobs`, `GET /api/v1/jobs/recommendations`, `POST /api/v1/jobs/sync` |
| 2. AI job recommendation engine | Complete | `backend/app/services/job_matching_service.py` (hybrid scoring + Groq contextual analysis) |
| 3. Groq integration | Complete | `backend/app/services/groq_service.py` (reused by `job_matching_service.py` and `assistant_service.py`) |
| 4. Neon database integration | Complete (migration generated; live Neon apply pending network) | `backend/app/db/models.py`, `backend/db/migrations/0004_jobs_matching_tracker.sql`, `backend/migrations/versions/0004_jobs_matching_tracker.py` |
| 5. Application tracker | Complete | `backend/app/services/application_service.py`, `backend/app/api/v1/applications.py`, `GET/POST/DELETE /api/v1/jobs/saved`, `GET/POST/PATCH/DELETE /api/v1/applications` |
| 6. API documentation | Complete | Updated [`docs/api.md`](docs/api.md) and [`docs/database.md`](docs/database.md) |
| 7. `WEEK3_REPORT.md` | Complete | This report |

---

## 3. Architecture & Key Changes

### 3.1 Reusable Groq Service (`backend/app/services/groq_service.py`)
- Reads `GROQ_API_KEY`, `GROQ_MODEL`, `GROQ_BASE_URL`, `GROQ_TIMEOUT_SECONDS`, and `GROQ_MAX_RETRIES` via `Settings`.
- Implements typed exception hierarchy: `GroqNotConfiguredError`, `GroqRateLimitError`, `GroqTimeoutError`, `GroqAPIError`, `GroqValidationError`.
- `structured_completion(...)` enforces `response_format={"type": "json_object"}` (with automatic fallback if a model rejects `response_format`), strips markdown code fences if present, parses JSON, and validates against a Pydantic `BaseModel`.
- Handles HTTP `429` (`Retry-After` / exponential backoff), transient `5xx` errors, and request timeouts.
- Refactored `backend/app/services/assistant_service.py` to reuse `GroqService`.

### 3.2 Provider-Independent Job Layer (`backend/app/services/job_providers.py`)
- `JobProvider` abstract interface with normalized `NormalizedJob` output (`title`, `company`, `company_details`, `description`, `responsibilities`, `required_skills`, `preferred_skills`, `experience_level`, `min_experience_years`, `max_experience_years`, `experience_requirements`, `education_requirement`, `location`, `work_mode`, `employment_type`, `salary_range`, `salary_min`, `salary_max`, `salary_currency`, `apply_url`, `posted_at`, `source`, `external_id`).
- Implemented adapters: `CuratedJobProvider`, `RemotiveJobProvider`, `ArbeitnowJobProvider`, `AdzunaJobProvider` (when `ADZUNA_APP_ID`/`ADZUNA_APP_KEY` are set), and `ExternalJsonFeedProvider` (when `EXTERNAL_JOBS_FEED_URL` is set).
- `upsert_jobs(...)` prevents duplicate jobs using `(source, external_id)` uniqueness both within incoming batches and in the database.

### 3.3 Hybrid AI Matching Engine (`backend/app/services/job_matching_service.py`)
- Reads the signed-in user's `Profile` and latest parsed `Resume` (`extracted_text` and `analysis.skills.detected`).
- Extracts candidate experience years, inferred seniority level, and education level deterministically.
- Computes transparent, deterministic numerical scores (never delegating score math to an LLM):
  - **Rule-based skill match (55%)**
  - **Semantic similarity (20%)** using token + bigram cosine similarity between candidate resume/profile and job title, description, responsibilities, and skills
  - **Experience compatibility (15%)**
  - **Education compatibility (10%)**
- Uses `GroqService.structured_completion(...)` (`POST /api/v1/jobs/{job_id}/analyze-match` or `include_ai=true`) to generate structured `recommendation_explanation`, `strengths`, `gaps_to_address`, `tailoring_tips`, and `interview_focus`, caching results in `job_match_results` keyed by `(user_id, job_id)` and `profile_fingerprint`, with deterministic fallback if Groq is unavailable.

### 3.4 Neon Database Schema (`0004_jobs_matching_tracker`)
Added 4 SQLAlchemy models (`backend/app/db/models.py`) and Alembic migration `0004_jobs_matching_tracker` (`backend/db/migrations/0004_jobs_matching_tracker.sql` & `backend/migrations/versions/0004_jobs_matching_tracker.py`):
- `jobs`: unique constraint `uq_jobs_source_external_id (source, external_id)`, check constraints for `work_mode` and `experience_level`, and indexes on `source`, `title`, `company`, `location`, `work_mode`, `experience_level`, `posted_at`.
- `saved_jobs`: `user_id` FK → `profiles.id` (`CASCADE`), `job_id` FK → `jobs.id` (`CASCADE`), unique `(user_id, job_id)`.
- `applications`: `user_id` FK → `profiles.id` (`CASCADE`), `job_id` FK → `jobs.id` (`CASCADE`), unique `(user_id, job_id)`, status check (`saved`, `applied`, `interviewing`, `selected`, `rejected`), `notes`, `applied_at`, `interview_date`.
- `job_match_results`: `user_id` FK → `profiles.id` (`CASCADE`), `job_id` FK → `jobs.id` (`CASCADE`), `resume_id` FK → `resumes.id` (`SET NULL`), score range check `0..100`, unique `(user_id, job_id)`.

### 3.5 Frontend (`frontend/src/pages/jobs-page.tsx`, `frontend/src/lib/career-api.ts`, `frontend/src/types/index.ts`)
- **Find Jobs** tab: search by keyword, role, company, location, work mode (`Remote`, `Hybrid`, `On-site`), experience level (`Entry`, `Mid`, `Senior`), required skill filter, candidate skills override, sorting (`Best match`, `Most recent`, `Highest salary`, `Company A-Z`), feed source selector, Sync Feeds button, pagination controls, and responsive job cards.
- **Job Details & AI Match Modal**: full job description, company details, responsibilities, experience/education requirements, score breakdown progress bars, Groq/Hybrid explanation, Run Groq AI Analysis action, bookmark toggle, and quick application tracking.
- **Saved Jobs** tab & **Application Tracker** tab: pipeline status counts, status filtering, status selector (`saved`, `applied`, `interviewing`, `selected`, `rejected`), interview date picker, personal notes editor, and delete action.

---

## 4. Verification Results

All checks below ran after the final code edits:

| Check | Command | Result |
| --- | --- | --- |
| Backend unit & API tests | `.\.venv\Scripts\python.exe -m pytest` | **53 passed** (46 existing + 7 new tests in `tests/test_jobs_week3.py` and `tests/test_sql_splitter.py`) |
| Backend linter | `.\.venv\Scripts\python.exe -m ruff check .` | **All checks passed!** |
| Frontend TypeScript check | `npm run typecheck` | **Passed** |
| Frontend unit/UI tests | `npm run test` | **10 passed** (`src/test/app.test.tsx`, mocked `career-api` and `auth`) |
| Frontend production build | `npm run build` | **Passed** (Vite 8.4.2 / Rolldown) |
| Alembic SQL generation | `.\.venv\Scripts\alembic.exe upgrade 0003_product_depth:0004_jobs_matching_tracker --sql` | **Valid DDL generated** |

---

## 5. Incomplete / Environment-Dependent Items

The following items could not be executed in the offline sandbox environment and should be run in a network-enabled environment with Neon and Groq access:

1. **Apply migration `0004_jobs_matching_tracker` to live Neon PostgreSQL**:
   - `alembic current` could not reach the Neon host inside the offline sandbox (`socket.gaierror: [Errno 11001] getaddrinfo failed`).
   - Run `cd backend && alembic upgrade head` against `DATABASE_URL` / `ALEMBIC_DATABASE_URL` before deploying or running live integration smoke tests.
2. **Live external API & Groq smoke tests**:
   - Groq structured JSON completions, Remotive, Arbeitnow, and Adzuna HTTP requests were verified using mocked `httpx.AsyncClient` responses in `pytest`, not against live third-party endpoints over the internet.
3. **Frontend end-to-end browser verification**:
   - Vitest tests verify rendered components against mocked API clients; Playwright/manual browser verification against a live FastAPI + Neon backend remains to be executed once Neon migrations are applied.
