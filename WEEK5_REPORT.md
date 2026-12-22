# Week 5 Report — AI Skill Gap Analyzer and Learning Planner

**Scope:** Classified skill gap detection (never inferring proficiency from resume keywords alone), user-confirmed skill assessments, Groq-powered structured skill analysis & personalized learning roadmaps, verified multi-type course catalog, dynamic roadmap adaptation on topic completion, Neon PostgreSQL schema & Alembic migration (`0006_skill_gap_learning_planner`), upgraded React + TypeScript dashboards, and automated tests.

**Status:** Implementation complete and verified offline; applying migration `0006_skill_gap_learning_planner` to live Neon PostgreSQL and live Groq API smoke tests require a network-enabled environment.

---

## 1. Executive Summary

Week 5 extends AI Career Compass with a **deterministic-core, Groq-assisted Skill Gap Analyzer and Dynamic Learning Planner** built directly on the existing FastAPI, SQLAlchemy / Neon PostgreSQL, `GroqService`, and React + TypeScript stack — preserving all Week 1–4 tables, endpoints, and data intact.

Key highlights:
- **Truthful Skill Gap Detection** (`skill_planner_service.py`): Compares confirmed `skill_assessments`, profile skills, resume keyword mentions, and target role / tracked `Job` requirements. Classifies every skill as **Strong**, **Intermediate**, **Beginner**, or **Missing**. Resume and profile keywords are explicitly flagged `unverified` and capped at **Beginner** until confirmed by the user.
- **Deterministic Numerical Integrity**: Readiness score (`0–100`), per-skill `gap_score`, module `progress_pct`, roadmap `progress_pct`, and priority recalculations are computed **strictly in backend logic** — generated LLM numbers are never trusted.
- **Structured Groq AI Skill Analysis & Roadmap Planning**: Reuses `GroqService.structured_completion_with_usage()` with strict Pydantic validation (`GroqSkillAnalysisPayload`, `GroqRoadmapPayload`, `GroqContextualTipPayload`) and graceful deterministic fallback on missing key, rate limit, timeout, or invalid JSON.
- **Verified Course & Resource Catalog** (`courses_catalog.py`, `public.courses`): Seeds real, verified URLs covering official documentation (`docs`), free online courses (`course`), official YouTube learning channels (`youtube`), tutorials (`tutorial`), and hands-on practical projects (`project`). AI plans resolve course IDs strictly from `public.courses` so no courses or links are invented.
- **Dynamic Learning Roadmap & Regeneration**: Completing a daily topic persists `user_progress`, recalculates module/roadmap progress, promotes covered skill assessments deterministically (without downgrading user-confirmed `strong` skills), recomputes remaining skill gaps and readiness score, dynamically adjusts future module priorities, and provides optional contextual next-step recommendations. Regeneration archives the prior roadmap and increments `version`.
- **Normalized Neon Schema & Migration**: Adds `courses`, `skill_assessments`, `learning_roadmaps`, `roadmap_modules`, and `user_progress` in SQLAlchemy (`models.py`), raw SQL (`0006_skill_gap_learning_planner.sql`), and Alembic (`0006_skill_gap_learning_planner.py`), keeping the legacy `roadmaps` table intact.
- **Upgraded React + TypeScript UI**: Full Week 5 **Skill Gap Dashboard** (`skill-gap-page.tsx`) and **Dynamic Learning Roadmap Timeline & Verified Courses Explorer** (`roadmap-page.tsx`).

---

## 2. Deliverables Checklist

| Deliverable | Status | Implementation |
| --- | --- | --- |
| 1. Skill gap analyzer | Complete | `backend/app/services/skill_planner_service.py`, `GET /api/v1/planner/skills/analysis`, `GET/PUT /api/v1/planner/skills/assessments`, `frontend/src/pages/skill-gap-page.tsx` |
| 2. AI course planner | Complete | `backend/app/data/courses_catalog.py`, `GET /api/v1/planner/courses`, verified `CourseCard` UI & explorer tab |
| 3. Dynamic learning roadmap | Complete | `POST /api/v1/planner/roadmaps/generate`, `POST /api/v1/planner/roadmaps/{id}/regenerate`, `PATCH /api/v1/planner/roadmaps/{id}/modules/{module_id}/topics/{topic_key}`, `frontend/src/pages/roadmap-page.tsx` |
| 4. Neon database integration | Complete (migration SQL verified; live Neon apply pending network) | `backend/app/db/models.py`, `backend/db/migrations/0006_skill_gap_learning_planner.sql`, `backend/migrations/versions/0006_skill_gap_learning_planner.py` |
| 5. Progress tracking | Complete | `public.user_progress`, deterministic module/roadmap recalculation, skill promotion, dynamic priority adjustment, archived version switcher |
| 6. `WEEK5_REPORT.md` | Complete | This report |

---

## 3. Architecture & Implementation Details

### 3.1 Neon PostgreSQL Schema (`0006_skill_gap_learning_planner`)
Five new tables (all user-scoped records cascade delete from `public.profiles(id)`):
- **`courses`**: Verified learning resources with `resource_type` check (`docs`, `course`, `youtube`, `tutorial`, `project`), `difficulty` check (`beginner`, `intermediate`, `advanced`), `estimated_hours` range check, unique `url`, `is_free`, `verified`, `description`, and `tags`.
- **`skill_assessments`**: Unique `(user_id, skill)` storing `proficiency` (`strong`, `intermediate`, `beginner`, `missing`), `confidence_score` (`0–100`), `source` (`user_confirmed`, `assessment`, `roadmap_completed`, `profile_unverified`), `evidence_notes`, `user_confirmed`, and `last_assessed_at`.
- **`learning_roadmaps`**: Stores `target_role`, optional `target_job_id` FK (`jobs.id SET NULL`), `hours_per_week`, `duration_weeks`, `career_priorities`, validated `ai_analysis` JSONB, backend-calculated `readiness_score` & `progress_pct`, `generation_mode`, `generation_model`, `version`, `is_active`, and `status` (`active`, `completed`, `archived`).
- **`roadmap_modules`**: Ordered weekly modules (`uq_roadmap_modules_order`) with `weekly_goal`, `focus_skills`, `priority` (`high`, `medium`, `low`), `estimated_hours`, `daily_tasks` JSONB, `practical_exercises` JSONB, `project_milestone`, verified `course_ids`, `status`, and `progress_pct`.
- **`user_progress`**: Unique `(user_id, module_id, topic_key)` tracking granular `status`, `hours_spent`, `notes`, and `completed_at`.

All existing Week 1–4 tables (including legacy `public.roadmaps`) and `/api/v1/skills/*` + `/api/v1/roadmaps/*` routes remain untouched and passing.

### 3.2 API Endpoints (`backend/app/api/v1/planner.py`)
All routes require JWT authentication and enforce strict `user_id == user.id` ownership checks (`404` on cross-user access):

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/planner/skills/analysis` | Classified skill gap detection + optional Groq AI analysis |
| `GET` | `/api/v1/planner/skills/assessments` | List authenticated user's saved proficiency assessments |
| `PUT` | `/api/v1/planner/skills/assessments` | Batch confirm or update proficiency levels |
| `GET` | `/api/v1/planner/courses` | Search/filter verified resource catalog (auto-seeds idempotently) |
| `POST` | `/api/v1/planner/roadmaps/generate` | Generate & persist a personalized Week 5 learning roadmap |
| `GET` | `/api/v1/planner/roadmaps` | List active and archived learning roadmaps |
| `GET` | `/api/v1/planner/roadmaps/latest` | Fetch active or latest learning roadmap |
| `GET` | `/api/v1/planner/roadmaps/{roadmap_id}` | Fetch a specific roadmap owned by the user |
| `POST` | `/api/v1/planner/roadmaps/{roadmap_id}/regenerate` | Archive old plan and regenerate v+1 around remaining gaps |
| `PATCH` | `/api/v1/planner/roadmaps/{roadmap_id}/modules/{module_id}/topics/{topic_key}` | Update topic progress, recalculate gaps & adjust future priorities |
| `DELETE` | `/api/v1/planner/roadmaps/{roadmap_id}` | Delete a roadmap owned by the user |

### 3.3 Skill Classification & Anti-Keyword-Guessing Rules
- **Weighted proficiency scores**: `strong = 100`, `intermediate = 65`, `beginner = 30`, `missing = 0`.
- **Role/job importance weights**: `core = 3` (requires `strong`), `advanced = 2` (requires `intermediate`), `tool = 1` (requires `beginner`).
- **Strict resume rule**: Skills detected only from resume text or unverified profile lists are capped at **`beginner`** with `needs_confirmation=True`, `proficiency_source="resume_unverified"` or `"profile_unverified"`, and displayed with an **Unverified** badge and confirmation control.
- **Dynamic promotion**: Completing every scheduled task for a skill promotes it deterministically (`missing -> beginner`, unconfirmed `beginner -> intermediate`) with `source="roadmap_completed"` while keeping `user_confirmed=False` so the learner confirms mastery.

### 3.4 Verified Course Catalog (`backend/app/data/courses_catalog.py`)
- Reuses all verified links from `SKILL_RESOURCES` and adds curated free courses (Harvard CS50P, CS50 SQL, Full Stack Open, freeCodeCamp, AWS Skill Builder, GitHub Skills), official YouTube learning channels (`@freecodecamp`, `@ArjanCodes`, `@ByteByteGo`, `@TechWorldwithNana`, `@statquest`, `@3blue1brown`, `@khanacademy`), official tutorials, and hands-on interactive projects (FastAPI SQL Tutorial, PGExercises, React Tic-Tac-Toe, Docker Hands-On Workshop, Learn Git Branching, Kaggle Learn).
- Zero fabricated URLs or invented course titles; Groq prompts explicitly forbid generating URLs/courses, and backend hydration resolves course objects strictly by UUID from `public.courses`.

### 3.5 Frontend (`skill-gap-page.tsx`, `roadmap-page.tsx`, `career-api.ts`, `types/index.ts`)
- **Skill Gap Analysis page**: Role + optional target Job selector, Strong/Intermediate/Beginner/Missing KPI cards with progress bars, backend readiness `ScoreRing`, unverified skill signal alert with bulk confirmation, interactive per-skill proficiency dropdown + **Confirm** button, **Run Groq AI analysis** button, recommended practice projects, and verified resource links.
- **Learning Roadmap page**: Personalized generator form (role, optional job, skills, hours/week, duration in weeks, career priority chips, Groq AI toggle), **Roadmap Timeline** tab with weekly goals, daily task checkboxes, module/overall progress bars, practical exercises, project milestones, verified `CourseCard` grid, dynamic next-step guidance banner, **Regenerate roadmap** button, archived version switcher, and **Verified Courses** searchable/filterable explorer tab.

---

## 4. Verification Results

| Check | Command | Result |
| --- | --- | --- |
| Backend full pytest suite | `backend\.venv\Scripts\python.exe -m pytest backend\tests -v` | **80 passed** (73 existing + 7 new tests in `test_planner_week5.py`) |
| Backend linter (`ruff`) | `backend\.venv\Scripts\python.exe -m ruff check --fix ...` | **All checks passed (0 remaining)** |
| Alembic SQL generation | `alembic upgrade 0005_ai_assistant_rag:0006_skill_gap_learning_planner --sql` | **Valid PostgreSQL DDL generated** |
| Frontend typecheck | `npm --prefix frontend run typecheck` | **Passed** |
| Frontend Vitest suite | `npm --prefix frontend run test` | **15 passed** (13 existing + 2 new Week 5 tests) |
| Frontend production build | `npm --prefix frontend run build` | **Passed** (2.19s) |

### Week 5 Test Coverage Matrix
- **SQL migration splitter**: verifies `0006_skill_gap_learning_planner.sql` splits cleanly and creates all 5 required tables.
- **Authentication**: verifies `401` on all new `/api/v1/planner/*` routes without a valid JWT.
- **Skill classification & anti-keyword inference**: verifies resume-only skills are capped at `beginner` (`resume_unverified`, `needs_confirmation=True`), then verifies confirmed `PUT /skills/assessments` updates levels and backend `readiness_score`.
- **Verified course catalog**: verifies all 5 resource types (`docs`, `course`, `youtube`, `tutorial`, `project`) seed cleanly with `verified=True` HTTPS URLs and type filtering.
- **Groq-generated roadmap & backend scoring**: verifies mocked Groq structured JSON produces tailored modules while backend resolves verified course IDs and computes progress/scores deterministically.
- **Invalid LLM output fallback**: verifies `GroqValidationError` degrades gracefully to deterministic skill analysis and deterministic roadmap generation without HTTP 500s.
- **Dynamic progress, regeneration & user isolation**: verifies completing tasks updates progress, promotes covered skills, recalculates readiness score, returns contextual recommendations, blocks cross-user access (`404`), and regenerates version `v2` while archiving `v1`.
- **Frontend UI tests**: verifies Skill Gap Dashboard renders unverified notice, proficiency matrix, and calls `saveSkillAssessments`; verifies Roadmap Timeline renders weekly modules, daily tasks, and updates UI dynamically on task completion.

---

## 5. Pending Environment-Dependent Steps

1. **Apply migration `0006_skill_gap_learning_planner` to live Neon PostgreSQL** (`cd backend && alembic upgrade head`) in a network-enabled environment.
2. **Smoke-test live Groq API calls** (`GET /api/v1/planner/skills/analysis?include_ai=true`, `POST /api/v1/planner/roadmaps/generate`, and topic completion contextual tips) with a live `GROQ_API_KEY`.
3. **End-to-end browser verification** against the live FastAPI + Neon backend to visually verify responsive layouts in light and dark themes.
