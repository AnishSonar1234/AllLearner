# Week 1 Report — AI Career Compass

> **Historical note:** this report describes the Week 1 build, when Supabase Auth
> was the identity provider. Authentication has since been replaced by Neon-backed
> first-party accounts and API-issued tokens (see `WEEK2_REPORT.md`, section 10).
> The rest of the document is preserved as a record of that milestone.

**Scope:** Foundation milestone — monorepo setup, working full-stack application,
authentication, database schema, and all planned screens with real behaviour.

**Status:** Complete and verified locally.

---

## 1. Executive summary

Week 1 delivered a usable end-to-end product rather than a visual prototype. A user
can create an account with Supabase, maintain a profile, analyse a real resume,
browse matched roles, inspect skill gaps, chat with the career assistant, generate
and tick off a learning roadmap, plan work on a calendar, and review progress
analytics.

The backend exposes 20+ versioned REST endpoints with JWT verification, async
PostgreSQL persistence, validation, structured errors and graceful degradation
when optional services are missing. The frontend is a responsive, themeable
single-page app with loading, error and empty states on every screen.

**Verification**

| Check | Command | Result |
| --- | --- | --- |
| Backend tests | `python -m pytest` | **27 passed** |
| Backend lint | `ruff check .` | **All checks passed** |
| Frontend type-check | `npm run typecheck` | **Passed** |
| Frontend tests | `npm run test` | **7 passed** |
| Production build | `npm run build` | **Passed**, code-split output |
| Production dependency audit | `npm audit --omit=dev` | **0 vulnerabilities** |

---

## 2. Requirements traceability

| Requirement | Delivered |
| --- | --- |
| Monorepo `frontend` / `backend` / `docs` | Yes, plus root `README.md`, `.gitignore`, `WEEK1_REPORT.md`. |
| Landing, Login, Register, Dashboard | Yes; real Supabase auth and redirect handling. |
| Resume Analyzer | Yes; upload, extraction, ATS score, history, detail and delete. |
| Job Recommendations | Yes; filters, match scoring and clear sample-data disclosure. |
| AI Career Assistant | Yes; guided mode always available, Groq optional. |
| Skill Gap Analysis | Yes; roles, readiness, prioritised gaps and resources. |
| Learning Roadmap | Yes; generation, persistence, task toggles, deletion, preview mode. |
| Calendar | Yes; month grid, agenda, create/edit/complete/delete, validation. |
| Progress Analytics | Yes; resume trend, activity, skills, roadmap and recommendations. |
| Settings | Yes; profile update, theme, password change, sign-out scopes. |
| Responsive sidebar / profile header | Yes; collapsible desktop rail, mobile drawer, header menu. |
| Reusable components | Yes; layout, state, cards, rings, alerts, dialogs, form primitives. |
| Modern SaaS design | Yes; Tailwind tokens, gradients, cards, dark mode, accessible focus states. |
| FastAPI init / routers / CORS | Yes; app factory, lifespan, CORS, GZip, request logging. |
| Health check | Yes; `/health` and `/health/live`, component status. |
| PostgreSQL connection | Yes; async SQLAlchemy + asyncpg against Neon, migration included. |
| Request validation | Yes; Pydantic v2 schemas and DB constraints. |
| Supabase auth + protected routes | Yes; JWT verification (JWKS or HS256) and route guard. |
| Initial user/profile schema | Yes; four tables, updated_at triggers and indexes. |
| Tests: nav, auth, DB, health | Yes; 7 frontend + 27 backend tests. |
| No hardcoded secrets | Yes; environment-only configuration, `.env.example` files. |
| No fake buttons / dead navigation | Yes; every action calls a real API or performs a real local action. |
| Inspect before changing | Yes; existing scaffold preserved and extended. |
| Run tests and fix errors | Yes; all suites green, production build clean. |

---

## 3. What was built

### 3.1 Frontend

**Stack:** React 18, TypeScript, Vite 5, Tailwind 3, Radix-based shadcn-style
primitives, React Router 7, Axios, Supabase JS, Recharts, date-fns, sonner.

**Pages**

| Route | Page | Key behaviour |
| --- | --- | --- |
| `/` | Landing | Value proposition, feature sections, CTAs. |
| `/login` | Login | Validation, error alerts, redirect to intended page. |
| `/register` | Register | Password rules, confirmation handling. |
| `/forgot-password` | Reset request | Supabase email reset. |
| `/reset-password` | New password | Session-aware reset flow. |
| `/app/dashboard` | Dashboard | Summary cards, charts, recommendations, quick actions. |
| `/app/resume` | Resume Analyzer | Drag/drop upload, score ring, sections, skills, suggestions, history. |
| `/app/jobs` | Job Matches | Search/level/remote/skill filters, match badges, missing skills. |
| `/app/assistant` | AI Career Assistant | Chat, context panel, suggested prompts, mode badge, disclaimer. |
| `/app/skill-gap` | Skill Gap Analysis | Role picker, readiness, strengths, prioritised gaps, resources. |
| `/app/roadmap` | Learning Roadmap | Generator, timeline, task completion, history, delete, preview state. |
| `/app/calendar` | Calendar | Month grid, selected-day agenda, CRUD dialog, upcoming list. |
| `/app/progress` | Progress Analytics | Resume trend, weekly activity, skill mix, profile completion. |
| `/app/settings` | Settings | Profile form, skills, avatar, theme, password, sign-out. |
| `*` | Not Found | Branded 404 with session-aware return link. |

**Foundations**

- Auth, profile and theme providers.
- Axios client with automatic bearer token and normalised errors.
- Typed API module for every endpoint.
- Protected route with configuration-required screen.
- Responsive sidebar, header with profile menu and theme toggle.
- Error boundary around the app.
- Shared loading, error, empty, stat and score components.

### 3.2 Backend

**Stack:** FastAPI, Pydantic v2, SQLAlchemy 2 async, asyncpg, PyJWT, pypdf,
python-docx.

**Modules**

- `core/config.py` — typed settings, URL normalisation, capability flags.
- `core/security.py` — JWKS/HS256 verification, issuer/audience checks.
- `api/deps.py` — current user and database dependencies.
- `api/v1/*` — health, auth, profiles, resumes, jobs, skills, assistant, roadmaps,
  calendar, analytics.
- `services/*` — resume scoring, job matching, skill gaps, roadmap generation,
  analytics aggregation, assistant guidance.
- `data/*` — curated roles, skill resources and sample jobs.
- `db/*` — async engine, session factory, ORM models.
- `main.py` — app factory, CORS, GZip, request logging, error handlers, lifespan.

**Operational behaviour**

- Missing database → `503` with `code: "database_unavailable"`; catalogue and
  preview features continue to work.
- Missing/invalid JWT → `401`.
- Oversized/unsupported resume → `413`/`415`.
- Validation and document errors → `422`.
- Health reports database, auth and assistant state as `ok`/`degraded`.

### 3.3 Database

- Neon PostgreSQL is the single application database.
- Supabase Auth stays separate for identity; `profiles.id` stores the Supabase
  user UUID without a cross-database foreign key.
- Migration for `profiles`, `resumes`, `roadmaps`, `calendar_events`.
- Foreign keys cascade from profiles to resumes, roadmaps and calendar events.
- `updated_at` triggers on every table.
- Profiles are created lazily by the API on first access, so no signup trigger is
  needed across the Supabase → Neon boundary.
- Indexes for resume history, roadmap recency and calendar dates.
- JSONB for skills, resume analysis and roadmap stages.
- No RLS on Neon: it is never queried from the browser, and every API query is
  scoped by the verified JWT subject.
- Connection-string normalisation handles Neon's `sslmode` and `channel_binding`.

See [docs/database.md](docs/database.md).

---

## 4. Architecture decisions

1. **Split identity from data.** Supabase Auth owns sessions; Neon owns all career
   data. The backend only verifies access tokens and never stores passwords or
   issues refresh tokens. The two stores are linked by the JWT subject UUID.
2. **One typed API client.** All network access flows through
   `src/lib/career-api.ts`, preventing ad-hoc URLs and duplicated error handling.
3. **Deterministic core, optional AI.** Resume scoring, job matching, skill gaps and
   roadmap generation are reproducible and testable. Groq is an optional
   enhancement that degrades to a guided advisor.
4. **Explicit degradation over false success.** When configuration is missing the UI
   says so and disables the action; the API returns structured errors. Roadmap
   previews are labelled `persisted: false`.
5. **Thin routers, thick services.** HTTP concerns stay in routers; business rules
   are unit-testable functions.
6. **SQLite for tests, Neon PostgreSQL for production.** A JSON variant type and
   SQLAlchemy `Uuid` keep the same models working in both.
7. **Reusable design system.** Shared primitives and state components keep pages
   consistent and future screens cheap to build.

More detail: [docs/architecture.md](docs/architecture.md).

---

## 5. API surface

Base path `/api/v1`, plus root health probes.

| Area | Endpoints |
| --- | --- |
| Health | `GET /health`, `GET /health/live` (also under `/api/v1`) |
| Auth | `GET /auth/me` |
| Profile | `GET /profiles/me`, `PATCH /profiles/me` |
| Resumes | `POST /resumes/analyze`, `GET /resumes/history`, `GET /resumes/{id}`, `DELETE /resumes/{id}` |
| Jobs | `GET /jobs/recommendations` |
| Skills | `GET /skills/roles`, `GET /skills/gap` |
| Assistant | `POST /assistant/chat` |
| Roadmaps | `POST /roadmaps/generate`, `GET /roadmaps`, `GET /roadmaps/latest`, `PATCH /roadmaps/{id}/tasks/{task_id}`, `DELETE /roadmaps/{id}` |
| Calendar | `GET /calendar/events`, `POST /calendar/events`, `PATCH /calendar/events/{id}`, `DELETE /calendar/events/{id}` |
| Analytics | `GET /analytics/summary` |

Full contracts and examples: [docs/api.md](docs/api.md).

---

## 6. Test coverage

### Backend — 27 tests

- Config: Neon URL normalisation, blank values treated as unset.
- Health: overall status, liveness, component reporting.
- Auth: identity shape, missing/invalid token, wrong audience/issuer.
- Profiles: get-or-create, partial update, ownership isolation, skill cleaning.
- Resumes: valid text analysis, unsupported type, empty upload, oversize, history,
  detail, delete, ownership.
- Jobs: skill override, search, level, remote, limits.
- Skills: role catalogue, gap scoring, unknown role.
- Assistant: guided mode, Groq provider call, provider failure fallback, context
  use, history limit.
- Roadmaps: generate, persist, task toggle, delete, preview without DB.
- Calendar: create/list/filter, invalid time order, update, delete, ownership.
- Analytics: empty and populated summaries.

### Frontend — 7 tests

- Landing page renders the headline and primary CTAs.
- Unknown routes show the 404 page.
- Anonymous access to `/app/dashboard` redirects to `/login`.
- Empty login form shows validation feedback.
- Successful sign-in opens the dashboard.
- Sidebar navigation reaches the Resume Analyzer.
- Signed-in users see the profile header and full navigation.

### Manual smoke checks

- `npm run build` produces separate chunks for React, charts, Supabase, UI and app
  code (largest ~408 kB, gzip ~110 kB).
- `ruff check .` passes after aligning the lint config with the codebase (long URL
  strings are intentionally exempt from `E501`).
- Backend starts and serves `/docs`; health reports `degraded` until real Supabase
  Auth and Neon values are supplied, by design.

---

## 7. Verification limits

This environment had **no live Supabase project and no Neon database**, so:

- Auth and persistence were tested through the mocked frontend auth layer and the
  SQLite-backed backend suite.
- The SQL migration was written and reviewed but **not executed against a live Neon
  database**.
- A real browser sign-up → email confirmation → sign-in → Neon write path still
  needs to be exercised once credentials are provided.

These are environment constraints, not missing implementation. Setup steps are in
the [README](README.md).

### Security note

- `react-router-dom` was upgraded to **7.18.7** to resolve high-severity runtime
  advisories (open redirect and ReDoS) in the 6.x line; type-check, tests and build
  all pass on 7. `npm audit --omit=dev` now reports **0 production vulnerabilities**.
- A full `npm audit` still reports issues confined to the **development toolchain**
  (Vite 5 dev server and Vitest 2 worker/mocker). They do not ship in the production
  bundle. A dedicated Vite/Vitest major upgrade is scheduled for Week 2 rather than
  being bundled into the foundation milestone.
- No secrets are committed. Service-role keys are backend-only.

---

## 8. Known issues and technical debt

| Item | Impact | Plan |
| --- | --- | --- |
| Vite 5 / Vitest 2 dev-tool advisories | Local tooling only | Upgrade to Vite 8 / Vitest 5 with regression pass. |
| Jobs are curated samples | Not live market data | Integrate a job provider behind `job_service`. |
| No original resume storage | Cannot re-download uploads | Add S3-compatible object storage if required. |
| No rate limiting | Public API abuse risk | Add gateway or middleware limits before deploy. |
| No migrations runner | Manual SQL application | Adopt Alembic using the direct Neon URL. |
| No account-deletion cleanup | Supabase and Neon are separate databases | Add a backend endpoint/job to delete Neon rows. |
| No end-to-end browser tests | Auth/DB path untested live | Add Playwright once credentials exist. |
| No CI pipeline | Checks are manual | Add GitHub Actions for lint, typecheck, tests and build. |
| Assistant has no streaming | Replies arrive at once | Add SSE/streaming later. |
| No reminders/notifications | Calendar is passive | Add scheduled email/push reminders. |

---

## 9. Next steps (Week 2)

1. **Connect live services:** apply the migration to Neon, run the app against real
   Supabase Auth, and verify sign-up, email confirmation, profile write, resume save
   and analytics.
2. **Deployment:** containerise the API, build the SPA, configure environment secrets
   and health checks.
3. **CI:** GitHub Actions running backend lint/tests and frontend
   typecheck/tests/build on every push.
4. **Dependency pass:** upgrade Vite/Vitest and re-run the full suite.
5. **Product depth:** live job feed, resume file storage, calendar reminders, and
   richer assistant streaming.
6. **Observability:** structured request logs are in place; add error tracking and
   metrics before real users.

---

## 10. Deliverables

```text
ai-career-compass/
├── README.md                  # Setup, features, env, scripts, limitations
├── WEEK1_REPORT.md            # This report
├── .gitignore
├── docs/
│   ├── architecture.md
│   ├── api.md
│   └── database.md
├── backend/                   # FastAPI service + tests + migration
└── frontend/                  # React SPA + tests + build config
```

**Bottom line:** the Week 1 foundation is complete, all automated checks pass, and
the remaining work is integration with live credentials and production hardening
rather than unfinished features.
