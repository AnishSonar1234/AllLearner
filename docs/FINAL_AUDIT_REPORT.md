# AI Career Compass — Final Audit Report

**Date:** 2026-12-24  
**Auditor Roles:** Senior Software Architect, Full-Stack Engineer, AI/ML & RAG Engineer, QA Engineer

---

## 1. Summary of Project Before Cleanup
- Well-structured monorepo (`frontend/` React + TypeScript + Vite + Tailwind, `backend/` FastAPI + SQLAlchemy + Alembic + Neon PostgreSQL + `pgvector`, `GroqService`).
- 190+ tracked files, **0** `print()` / `console.log()` / `debugger` / `TODO` / `FIXME` statements, **0** unreferenced frontend source files, **0** unused npm dependencies.
- Extended Ruff check (`F401, F841, F811, E711, E712, B007, B018, SIM102, SIM103, PERF`) found **0** unused imports/variables and only 13 minor `PERF401` + 2 `SIM102` style items.
- **8 real LLM/formatting bugs** from `LLM_EVAL_REPORT.md` were still open in `assistant_service.py` and `skill_planner_service.py`.
- `student_credentials.txt` was tracked in Git (flagged as security advisory `KI-01`).

## 2. Files Removed
- **None.** Safety audit confirmed zero dead/unreferenced source files, and no migrations, schemas, or required configs were deleted.

## 3. Files Refactored / Modified
- [`backend/app/services/assistant_service.py`](../backend/app/services/assistant_service.py) — Fixed `_EXCESS_BOLD_RE`, added `_STATUS_EMOJI_MAP` conversion (`✅`→`Yes`, `❌`→`No`, `⚠️`→`Warning`), normalized `【S1】` / `[ S1 ]` → `[S1]`, bumped `max_tokens` `900 → 1500` (REST & SSE), tightened `SYSTEM_PROMPT` (no-resume notice, placeholder metrics, anti-injection, Hinglish script preservation).
- [`backend/app/services/skill_planner_service.py`](../backend/app/services/skill_planner_service.py) — Increased Groq `max_tokens`/`timeout` (`900 → 1400, 40s` and `300 → 500, 25s`) and simplified 2 nested `if` statements (`SIM102`).
- [`backend/tests/test_week6_smart_calendar.py`](../backend/tests/test_week6_smart_calendar.py) — Added `test_assistant_postprocess_reply_fixes_eval_bugs`.
- [`README.md`](../README.md) — Updated documentation links for the complete final audit suite.

*(Plus Week 6 implementation completed in the same session: FullCalendar Smart Calendar, AI Timetable Generator, `user_preferences`, `study_sessions`, `notifications`, real Dashboard Analytics, `RateLimitMiddleware`, magic-byte upload checks, JSON logs, Neon pooling `statement_cache_size=0`, `/health/ready`, migration `0007_smart_calendar_week6`, Vercel/Render/Railway configs.)*

## 4. Dependencies Removed or Added
- **Removed:** None (all `frontend/package.json` dependencies verified referenced).
- **Added (Week 6):**
  - Frontend: `@fullcalendar/core`, `@fullcalendar/react`, `@fullcalendar/daygrid`, `@fullcalendar/timegrid`, `@fullcalendar/list`, `@fullcalendar/interaction` (for Daily/Weekly/Monthly/List Smart Calendar).
  - Backend: `tzdata>=2024.1` (reliable IANA timezone handling across Windows & Linux).

## 5. Bugs Identified and Fixed
1. `_EXCESS_BOLD_RE` matched across table pipes/newlines, corrupting Markdown bolding — fixed to `r"\*\*([^*\n|]{45,})\*\*"`.
2. `_EMOJI_RE` deleted `✅`/`❌` table cell values, leaving blank cells — fixed with `_STATUS_EMOJI_MAP`.
3. `max_tokens=900` truncated detailed answers mid-table/mid-sentence — raised to `1500`.
4. Fullwidth `【S1】` and spaced `[ S1 ]` citations broke inline citation linking — normalized to `[S1]`.
5. `SYSTEM_PROMPT` lacked explicit no-resume notice, placeholder metric rule, raw-JSON injection refusal, and Hinglish script preservation — tightened.
6. Week 5 `skill_planner_service.py` fell back prematurely under `openai/gpt-oss-120b` reasoning-token overhead — raised `max_tokens`/`timeout`.
7. Migration revision ID `0007_smart_calendar_notifications` (33 chars) exceeded Alembic's `VARCHAR(32)` `version_num` on live Neon — shortened to `0007_smart_calendar_week6` (25 chars) and migrated cleanly.
8. Windows Python lacked `tzdata` for `ZoneInfo("UTC")` — added `tzdata>=2024.1` and safe UTC fallback.

## 6. Architecture Overview
See [`docs/ARCHITECTURE.md`](ARCHITECTURE.md) and [`docs/ARCHITECTURE.txt`](ARCHITECTURE.txt). Single Neon PostgreSQL database (`23` tables, `pgvector=True`, rev `0007_smart_calendar_week6`), FastAPI modular service layer (`13` routers, `21` services), React 18 + TS + Vite SPA.

## 7. RAG Implementation Status
See [`docs/RAG_PIPELINE.md`](RAG_PIPELINE.md) and [`docs/RAG_PIPELINE.txt`](RAG_PIPELINE.txt).
- **Implemented:** User-scoped ingestion (11 DB sources + ephemeral JD), `pypdf`/`python-docx` extraction, paragraph/sentence chunking (`750/120`), embeddings (`local` default, optional `openai`/`ollama`), Neon `pgvector` storage + `json_sql` fallback, cosine Top-K (`6`), cited context construction, Groq generation + guided fallback, REST & SSE delivery.
- **Not Implemented:** Cross-encoder reranking, external third-party career document corpus, continuous CI LLM-judge evaluations.

## 8. User Workflow Implementation Status
See [`docs/USER_WORKFLOW.md`](USER_WORKFLOW.md) and [`docs/USER_WORKFLOW.txt`](USER_WORKFLOW.txt). All 17 core workflow steps are implemented end-to-end; outbound SMTP emails require `SMTP_*` env vars.

## 9. Testing Results
See [`docs/TESTING_RESULTS.md`](TESTING_RESULTS.md) and [`docs/TESTING_RESULTS.txt`](TESTING_RESULTS.txt).
- Backend pytest: **88 / 88 PASS** (7.92s)
- Backend ruff: **PASS** (0 errors)
- Frontend `tsc -b`: **PASS** (0 errors)
- Frontend Vitest: **17 / 17 PASS**
- Frontend `vite build`: **PASS** (`dist/` built cleanly)
- Live Neon DB: **PASS** (`2048.1 ms`, `0007_smart_calendar_week6`, `pgvector=True`, `23` tables, `101` courses, `12` jobs)
- Live Groq API: **PASS** (`2029.8 ms`, `openai/gpt-oss-120b`, `reply='OK'`, `tokens=114`)
- Real browser E2E visual QA / Cloud deploy: **BLOCKED** (no Playwright or Vercel/Render/Railway CLI/credentials installed).

## 10. AI/RAG Evaluation Results
See [`docs/EVALS.md`](EVALS.md) and [`docs/EVALS.txt`](EVALS.txt).
- Offline RAG retrieval (8 docs, 8 queries, `hashed-ngram-v1-256`): **P@1 = 0.625**, **Recall@3 = 0.875**, **MRR = 0.729**, **avg latency = 3.07 ms**.
- Resume extraction (3 personas): **Contact accuracy = 1.000 (9/9)**, **Skill recall = 1.000 (18/18)**, **ATS determinism = 1.000 (3/3)**.
- Live 23-case student eval (`LLM_EVAL_REPORT.md`, prior run): 15 strong PASS, 6 minor PASS, 2 WARN, 0 leaks/fake URLs.

## 11. Known Issues & Limitations
See [`docs/KNOWN_ISSUES.md`](KNOWN_ISSUES.md) (`KI-01` through `KI-10`).

## 12. Security Observations
- **Pass:** Argon2id passwords, HS256 JWT validation, strict `user_id` scoping (`404` cross-user), PDF/DOCX magic-byte checks, tiered rate limiting (`429` + `Retry-After`), security headers (`nosniff`, `DENY`, `Referrer-Policy`, `Permissions-Policy`), `.env` git-ignored, zero secrets in frontend code/bundles.
- **Advisory (`KI-01`):** `student_credentials.txt` is tracked in Git — remove it and rotate demo passwords before making the repo public.

## 13. Deployment Readiness
- **Ready to deploy** via [`frontend/vercel.json`](../frontend/vercel.json), [`render.yaml`](../render.yaml), and [`backend/railway.json`](../backend/railway.json).
- Neon PostgreSQL is already migrated to `0007_smart_calendar_week6 (head)`.
- Follow [`docs/deployment.md`](deployment.md) for Vercel + Render/Railway setup.

## 14. Recommended Next Improvements
1. Remove `student_credentials.txt` from Git tracking and rotate demo passwords.
2. Deploy to Vercel + Render/Railway and run browser responsive visual QA + live 23-case LLM re-evaluation.
3. Enable neural embeddings (`EMBEDDING_PROVIDER=openai` or `ollama`) to lift RAG MRR above `0.729`.
4. Add Redis-backed rate limiting when scaling beyond one backend instance.
5. Curate a labeled `(profile, job)` dataset to measure job recommendation nDCG/Precision@K.
