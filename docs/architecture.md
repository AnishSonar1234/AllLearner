# Architecture

AI Career Compass is a three-tier application:

1. **React SPA** — rendering, navigation, forms, charts and Supabase auth UI.
2. **FastAPI service** — JWT verification, business logic, file parsing, scoring and
   persistence.
3. **Supabase Auth + Neon PostgreSQL** — identity provider plus a separate
   relational store for all application data.

```mermaid
flowchart LR
  U[Browser] -->|sign in / session| SB[(Supabase Auth)]
  U -->|axios + Bearer JWT| API[FastAPI /api/v1]
  API -->|verify JWKS or HS256| SB
  API -->|async SQLAlchemy| PG[(Neon PostgreSQL)]
  API -. optional .-> GROQ[Groq API]
```

---

## Repository boundaries

| Layer | Location | Responsibility |
| --- | --- | --- |
| Pages | `frontend/src/pages` | Route-level screens; data loading and presentation. |
| Shared UI | `frontend/src/components` | Layout, state, widgets and Radix primitives. |
| Providers | `frontend/src/providers` | Auth session, profile cache, theme. |
| API client | `frontend/src/lib/career-api.ts` | Typed calls for every backend endpoint. |
| HTTP client | `frontend/src/lib/api.ts` | Axios instance, auth header, error normalisation. |
| Routers | `backend/app/api/v1` | HTTP contracts, status codes, dependency wiring. |
| Services | `backend/app/services` | Business rules (scoring, matching, planning, analytics). |
| Schemas | `backend/app/schemas` | Pydantic validation and response contracts. |
| Persistence | `backend/app/db` | Async engine, session lifecycle, ORM models. |
| Core | `backend/app/core` | Settings, JWT verification, logging middleware. |
| Catalogues | `backend/app/data` | Curated roles, skills, learning resources and sample jobs. |

**Rule of thumb:** routers do not contain business rules; services do not know about
HTTP; the frontend never talks to PostgreSQL directly.

---

## Frontend architecture

### Composition and routing

`App.tsx` mounts providers and the router:

```text
ThemeProvider
└── AuthProvider
    └── BrowserRouter
        ├── public routes: /, /login, /register, /forgot-password, /reset-password
        ├── ProtectedRoute → AppShell → /app/{dashboard,resume,jobs,assistant,
        │                                skill-gap,roadmap,calendar,progress,settings}
        └── * → NotFoundPage
```

- `ProtectedRoute` waits for the auth session to resolve, then either renders the
  workspace or redirects to `/login` while preserving the attempted path.
- `AppShell` provides the responsive sidebar, header and `ProfileProvider`.
- Navigation labels/icons live in `src/config/navigation.ts`, so the sidebar,
  mobile menu and header stay in sync.

### State model

- **Auth state** comes from Supabase (`getSession` + `onAuthStateChange`). The
  provider exposes `session`, `user`, `signIn`, `signUp`, `signOut`,
  `resetPassword` and `updatePassword`.
- **Profile state** is fetched once inside the workspace and shared through
  `ProfileProvider`; pages read it to pre-fill forms without extra requests.
- **Page state** is local (`useState`/`useEffect`) with explicit `loading` and
  `error` fields. No global store is needed at this scale.
- **Theme state** supports light/dark/system and is persisted client-side.

### Data access and errors

- `src/lib/api.ts` creates a single Axios instance from `VITE_API_BASE_URL`,
  attaches the current Supabase access token, and maps failures to readable
  messages via `getApiErrorMessage`.
- `src/lib/career-api.ts` wraps every endpoint in a typed function, so pages never
  hand-build URLs.
- `src/types/index.ts` mirrors backend Pydantic schemas.
- Every page renders one of four states: loading, error with retry, empty with a
  next action, or data. Errors never fail silently.

### Degraded configuration

If Supabase env vars are absent, `isSupabaseConfigured` is false. Auth screens show
a configuration alert and disable submission instead of pretending to log in. The
backend behaves the same way: optional integrations report themselves through
`/health` and persistence-only routes return a structured `503`.

---

## Backend architecture

### Request lifecycle

```text
Request
  → RequestContextMiddleware (request id + timing + access log)
  → CORS / GZip
  → Router dependency:
        CurrentUser   → verify Supabase JWT, build AuthUser
        DbSession     → open AsyncSession (or raise DatabaseUnavailableError)
        OptionalDbSession → session or None for catalogue-only features
  → Router → Service → ORM → PostgreSQL
  → Pydantic response model
  → Exception handler (validation / database unavailable / unhandled)
```

### Configuration

`app/core/config.py` is a cached `pydantic-settings` object. It:

- normalises `postgres://` and `postgresql://` to `postgresql+asyncpg://`
- converts libpq `sslmode` to asyncpg `ssl` and drops Neon's `channel_binding`
- derives the JWT issuer and JWKS URL from `SUPABASE_URL`
- exposes capability flags (`database_configured`, `auth_configured`,
  `groq_configured`)

Blank strings are treated as unset, so an example `.env` does not create false
positives.

### Authentication and authorisation

1. The client sends `Authorization: Bearer <supabase access token>`.
2. `app/core/security.py` verifies:
   - signature — JWKS (RS256/ES256) for modern projects, HS256 secret for legacy
   - audience — `SUPABASE_JWT_AUDIENCE` (default `authenticated`)
   - issuer — derived from `SUPABASE_URL` or overridden
   - expiry
3. The decoded subject (`sub`) becomes the user id.
4. Every query is scoped by `user_id`; ownership is enforced in the service/router.
   Neon is never queried from the browser, so there is no RLS layer to rely on.

There are no passwords or refresh tokens in the backend. Supabase owns the auth
lifecycle; Neon owns the data and links to it by the same UUID.

### Database access

- `app/db/session.py` lazily creates an async engine, tracks a session factory and
  handles disposal at shutdown.
- `DATABASE_URL` is the Neon pooled URL; schema changes use the direct
  `DATABASE_URL_UNPOOLED` URL outside the API.
- `init_db()` only creates tables when explicitly enabled (`AUTO_CREATE_TABLES`);
  production uses Alembic (`backend/migrations`) for triggers, indexes and checks.
- If no database is configured, `DbSession` raises `DatabaseUnavailableError`,
  which the app factory converts to a consistent `503` payload.
- Profiles have no foreign key to `auth.users` (different database); the API creates
  them lazily and scopes every dependent row by `user_id`.
- Models use a `JSON().with_variant(JSONB, "postgresql")` type so the same ORM code
  works against PostgreSQL in production and SQLite in tests.

### Service layer

| Service | Responsibility |
| --- | --- |
| `profile_service` | Get-or-create profile on first authenticated write. |
| `resume_service` | Extract text, score ATS, detect sections/skills, generate suggestions. |
| `job_service` | Score and filter curated roles against a skill set. |
| `skill_service` | Role catalogue, readiness scoring, prioritised gaps and resources. |
| `roadmap_service` | Turn a role + skills + weekly hours into staged tasks. |
| `analytics_service` | Aggregate resume, roadmap, calendar and skill data. |
| `assistant_service` | Guided advisor or optional Groq call, with disclaimer. |

### Error contract

| Status | Meaning |
| --- | --- |
| `400` | Invalid input that is not a schema violation (e.g. empty upload). |
| `401` | Missing/invalid/expired token. |
| `404` | Resource not found or not owned by the caller. |
| `413` | Resume exceeds the size limit. |
| `415` | Unsupported resume extension. |
| `422` | Pydantic validation error or unreadable document. |
| `503` | Database not configured/unreachable. |

Validation errors use FastAPI's standard `detail` array. Operational errors use a
string `detail`; database-unavailable errors also include `code`.

---

## Key flows

### Sign-in

```mermaid
sequenceDiagram
  participant B as Browser
  participant S as Supabase Auth
  participant A as FastAPI
  B->>S: signInWithPassword(email, password)
  S-->>B: session + access token
  B->>A: GET /api/v1/profiles/me (Bearer token)
  A->>S: fetch JWKS (cached) and verify JWT
  A->>A: load or create profile scoped to sub (Neon)
  A-->>B: profile JSON
```

### Resume analysis

1. Client sends multipart upload.
2. Backend validates extension, empty file and size before parsing.
3. `extract_text` dispatches by suffix (pypdf, python-docx, or UTF-8 text).
4. `analyze_resume` scores sections, contact details, keyword coverage, length and
   skills against the profile target role.
5. If a DB session exists, the result is saved and returned with `persisted: true`;
   otherwise the analysis is still returned (`persisted: false`, no history).
6. Analytics reads the stored scores for trends.

### Assistant

1. Client sends the new message, prior turns and a small context object.
2. Backend caps history to the last ten turns and appends the new message.
3. With a key, Groq (OpenAI-compatible endpoint) returns prose; without one, the
   guided engine composes a role-aware reply from the profile context.
4. Response includes `mode`, `suggested_prompts` and a disclaimer.

---

## Cross-cutting concerns

- **Logging**: request id and duration are added by middleware and exposed as
  `X-Request-ID` and `X-Process-Time-Ms`.
- **Validation**: Pydantic enforces lengths, enums and time ordering; the UI mirrors
  the important checks for fast feedback.
- **Testing**: SQLite + signed JWTs let the backend suite run without external
  services; the frontend mocks Supabase and the API client.
- **Performance**: catalogue and scoring work is in-memory and synchronous; database
  work is async. Charts are code-split from the main bundle at build time.

---

## Extension points

- Replace the curated job catalogue with a live provider behind `job_service`.
- Use Alembic migrations (async engine, direct Neon URL) for every schema change.
- Introduce background jobs for email reminders and calendar notifications.
- Add server-side rate limiting and audit logging at the API gateway.
- Store resume originals in S3-compatible object storage if download/history is needed.
- Add streaming responses to the assistant for a more interactive feel.

---

## Deployment and operations

### Images

- `backend/Dockerfile`: Python 3.13 slim, non-root `app` user, runtime
  requirements only, `uvicorn` on port 8000 and a `/health/live` probe.
- `frontend/Dockerfile`: multi-stage Node 24 build -> nginx 1.29 alpine. Vite
  variables are supplied as build args. nginx serves hashed assets with immutable
  caching, falls back to `index.html` for client routes and proxies `/api/` and
  `/health` to `backend:8000`.

### Compose

`docker-compose.yml` runs `backend` and `frontend`, waits on the API health check
and exposes a `tools` profile service that runs `alembic upgrade head` once.
Application secrets come from a root `.env` file at runtime; the frontend build
only receives the public Supabase URL and anon key.

### CI

`.github/workflows/ci.yml` runs four jobs:

| Job | Purpose |
| --- | --- |
| Backend | Ruff and pytest on Python 3.13. |
| Frontend | `npm ci`, type-check, Vitest and production build on Node 24. |
| Migrations | PostgreSQL 17 service; upgrade, downgrade, upgrade. |
| Docker | Build both images with BuildKit. |

No workflow secrets are required; deployment credentials belong in the target
platform, not the repository.
