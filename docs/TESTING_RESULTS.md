# AI Career Compass — Testing Results

**Date:** 2026-12-24  
**Backend Test Framework:** `pytest` (FastAPI `TestClient` + isolated SQLite `test_app.db`)  
**Frontend Test Framework:** `vitest` v5.1.2 (`jsdom` + `@testing-library/react`)  
**Linter / Typecheck:** `ruff`, `tsc -b`  
**Live Services Checked (read-only):** Neon PostgreSQL (`0007_smart_calendar_week6`), Groq API (`openai/gpt-oss-120b`)

---

## Summary Counts

| Suite | Command | Total | Passed | Failed | Blocked | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| Backend unit/API/E2E/security | `.\backend\.venv\Scripts\python.exe -m pytest backend\tests` | **88** | **88** | 0 | 0 | 7.92s, 2 deprecation warnings |
| Backend linter | `.\backend\.venv\Scripts\python.exe -m ruff check backend` | — | Pass | 0 | 0 | 0 errors (`E,F,I,B,UP`) |
| Frontend TypeScript | `npm --prefix frontend run typecheck` | — | Pass | 0 | 0 | `tsc -b --pretty false` clean |
| Frontend Vitest | `npm --prefix frontend run test` | **17** | **17** | 0 | 0 | 2 test files (`app.test.tsx`, `week6.test.tsx`) |
| Frontend production build | `npm --prefix frontend run build` | — | Pass | 0 | 0 | `dist/` built cleanly |
| Live Neon DB connectivity | `live_check.py` (read-only) | 1 | 1 | 0 | 0 | `2048.1 ms`, `23` tables, `pgvector=True` |
| Live Groq API connectivity | `live_check.py` (`max_tokens=256`) | 1 | 1 | 0 | 0 | `2029.8 ms`, `reply='OK'`, `tokens=114` |
| Live browser visual E2E | — | — | — | — | **1** | Not run (no Playwright/deployed browser URL) |
| Live Vercel / Render deploy | — | — | — | — | **1** | Blocked (no platform CLI/credentials installed) |

---

## Detailed Test Matrix

| Test ID | Test Case | Expected Result | Actual Result | Status | Evidence |
| --- | --- | --- | --- | --- | --- |
| FE-01 | Production Vite build | Clean bundle in `frontend/dist` | Built cleanly (`2459` modules transformed) | **PASS** | `npm run build` exit 0 |
| FE-02 | TypeScript strict typecheck | 0 compile errors | 0 errors | **PASS** | `npm run typecheck` exit 0 |
| FE-03 | Landing, NotFound, Auth redirect & login form | Renders & validates cleanly | All assertions passed | **PASS** | `app.test.tsx` |
| FE-04 | Protected navigation & header profile | Routes switch cleanly | Passed | **PASS** | `app.test.tsx` |
| FE-05 | Assistant SSE streaming, headings, tables & RAG citations | Renders HTML tables & source cards | Passed | **PASS** | `app.test.tsx` |
| FE-06 | Jobs hybrid cards, tracker tabs & source selector | Renders cleanly | Passed | **PASS** | `app.test.tsx` |
| FE-07 | Skill Gap matrix, unverified warning & roadmap timeline | Renders & updates dynamically | Passed | **PASS** | `app.test.tsx` |
| FE-08 | Smart Calendar FullCalendar Month/Week/Day & AI Timetable dialog | Renders views & invokes `generateAiTimetable` | Passed | **PASS** | `week6.test.tsx` |
| FE-09 | Notification bell unread badge & mark-all-read | Shows `1` badge & calls `markAllNotificationsRead` | Passed | **PASS** | `week6.test.tsx` |
| FE-10 | Real browser responsive/dark-mode visual QA | No layout overflow across viewports | Not executed in browser | **BLOCKED** | No Playwright / live deployed URL |
| BE-01 | FastAPI startup, `/health/live`, `/health/ready`, `/metrics` | HTTP `200`, security headers present | Passed | **PASS** | `test_health.py`, `test_week6_smart_calendar.py` |
| BE-02 | Auth register, login, password reset, logout, delete cascade | Full lifecycle + Argon2id + HS256 JWT | Passed | **PASS** | `test_auth.py` |
| BE-03 | Resume PDF/DOCX/TXT extraction, download & delete | Rejects oversized (`413`), invalid type (`415`), fake PDF (`422`) | Passed | **PASS** | `test_resumes.py`, `test_week6_smart_calendar.py` |
| BE-04 | Jobs search, filters, hybrid matching, sync dedupe & tracker | Accurate scoring, dedupe & CRUD | Passed | **PASS** | `test_jobs_week3.py` |
| BE-05 | Skill classification & verified course catalog | Resume-only capped at `beginner`; 101 verified URLs | Passed | **PASS** | `test_planner_week5.py` |
| BE-06 | Calendar CRUD, overlap `409`, reschedule, preferences, timezone | Strict validation (`Asia/Kolkata` ok, invalid `422`) | Passed | **PASS** | `test_features.py`, `test_week6_smart_calendar.py` |
| BE-07 | AI Timetable Generator + locked event preservation + recovery | Zero overlaps; preserves locked interviews; recovers missed | Passed | **PASS** | `test_week6_smart_calendar.py` |
| BE-08 | E2E integration: Profile→Resume→Gaps→Roadmap→Notifications→Analytics | Real metrics aggregated; milestone & missed notifications emitted | Passed | **PASS** | `test_week6_smart_calendar.py` |
| BE-09 | Migration SQL splitter (`0001`..`0007`) | Clean statement splitting | Passed | **PASS** | `test_sql_splitter.py`, `test_week6_smart_calendar.py` |
| DB-01 | Live Neon PostgreSQL connectivity & schema | `connected`, `0007_smart_calendar_week6`, `pgvector=True` | `2048.1 ms`, `23` tables, `101` courses, `12` jobs | **PASS** | `live_check.py` |
| AI-01 | Live Groq API (`openai/gpt-oss-120b`) connectivity | Returns `'OK'` | `2029.8 ms`, `reply='OK'`, `tokens=114` | **PASS** | `live_check.py` |
| AI-02 | Groq failure fallback (timeout / `429` / invalid JSON) | Graceful deterministic fallback, no `500` | Passed | **PASS** | `test_week6_smart_calendar.py`, `test_planner_week5.py` |
| AI-03 | `_postprocess_reply` eval regression fixes | `✅`→`Yes`, `❌`→`No`, `【S1】`→`[S1]`, preserves short bold | Passed | **PASS** | `test_week6_smart_calendar.py` |
| AI-04 | RAG retrieval eval (offline, 8 queries) | Measurable P@1, R@3, MRR | `P@1=0.625`, `R@3=0.875`, `MRR=0.729` | **PASS** | `eval_rag_and_resume.py` |
| SEC-01 | Unauthorized access (`401`) on protected routes | Rejected with `401` | Passed | **PASS** | All test modules |
| SEC-02 | Cross-user data isolation (`404`) | Blocked across events, notifications, roadmaps, chats, resumes | Passed | **PASS** | `test_week6_smart_calendar.py`, `test_planner_week5.py`, `test_assistant_rag_week4.py` |
| SEC-03 | Fake PDF magic-byte validation | Rejected `422` | Passed | **PASS** | `test_week6_smart_calendar.py` |
| SEC-04 | Tiered sliding-window rate limiter | Blocks 3rd request when limit=2 (`Retry-After >= 1`) | Passed | **PASS** | `test_week6_smart_calendar.py` |
| SEC-05 | Security headers (`nosniff`, `DENY`, `Referrer-Policy`) | Present on responses | Passed | **PASS** | `test_week6_smart_calendar.py` |
| SEC-06 | Secret exposure audit | No secrets in frontend bundle or code; `.env` git-ignored | `student_credentials.txt` tracked in Git! | **FAIL (Advisory)** | `git ls-files` (see `KNOWN_ISSUES.md`) |

---

## Known Issues & Recommendations
- Remove `student_credentials.txt` from Git tracking and rotate any shared demo passwords before making the repository public.
- Run Playwright / manual browser QA across light & dark themes after deploying to Vercel + Render/Railway.
- Optional: upgrade 2 Starlette deprecation warnings (`httpx2` and `HTTP_422_UNPROCESSABLE_ENTITY`).
