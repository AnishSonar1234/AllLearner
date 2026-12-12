# Architecture

AI Career Compass is a three-tier application:

1. **React SPA** — rendering, navigation, forms, charts and authentication UI.
2. **FastAPI service** — authentication, token verification, business logic, file
   parsing, scoring and persistence.
3. **Neon PostgreSQL** — accounts, password-reset tokens and every relational
   application record.

```mermaid
flowchart LR
  U[Browser] -->|register / login| API[FastAPI /api/v1]
  API -->|issue HS256 bearer token| U
  U -->|axios + Bearer token| API
  API -->|async SQLAlchemy| PG[(Neon PostgreSQL)]
  API -. optional SMTP .-> MAIL[Password reset email]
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
| Auth client | `frontend/src/lib/auth.ts` | Register/login/logout and reset calls plus session storage. |
| Routers | `backend/app/api/v1` | HTTP contracts, status codes, dependency wiring. |
| Services | `backend/app/services` | Business rules (auth, scoring, matching, planning, analytics). |
| Schemas | `backend/app/schemas` | Pydantic validation and response contracts. |
| Persistence | `backend/app/db` | Async engine, session lifecycle, ORM models. |
| Core | `backend/app/core` | Settings, JWT/password security, logging middleware. |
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

- `ProtectedRoute` waits for the stored session to resolve, then either renders the
  workspace or redirects to `/login` while preserving the attempted path.
- `AppShell` provides the responsive sidebar, header and `ProfileProvider`.
- Navigation labels/icons live in `src/config/navigation.ts`, so the sidebar,
  mobile menu and header stay in sync.

### State model

- **Auth state** is owned by `AuthProvider`. It reads `{access_token, user}` from
  `localStorage`, revalidates with `GET /auth/me`, and exposes `user`, `loading`,
  `signIn`, `signUp`, `signOut`, `requestPasswordReset`, `resetPassword` and
  `changePassword`.
- A `401` from any API call clears the stored session and emits an event that makes
  the provider log the user out immediately.
- **Profile state** is fetched once inside the workspace and shared through
  `ProfileProvider`; pages read it to pre-fill forms without extra requests.
- **Page state** is local (`useState`/`useEffect`) with explicit `loading` and
  `error` fields. No global store is needed at this scale.
- **Theme state** supports light/dark/system and is persisted client-side.

### Data access and errors

- `src/lib/api.ts` creates a single Axios instance from `VITE_API_BASE_URL`,
  attaches the stored bearer token, and maps failures to readable messages via
  `getApiErrorMessage`.
- `src/lib/auth-storage.ts` is the only module that reads or writes the token and
  cached user.
- `src/lib/career-api.ts` wraps every endpoint in a typed function, so pages never
  hand-build URLs.
- `src/types/index.ts` mirrors backend Pydantic schemas.
- Every page renders one of four states: loading, error with retry, empty with a
  next action, or data. Errors never fail silently.

### Degraded configuration

The frontend always targets the API. If the API or database is unavailable,
requests surface an actionable error while public pages still render. The backend
reports capability flags through `/health`, and persistence-only routes return a
structured `503`.

---

## Backend architecture

### Request lifecycle

```text
Request
  → RequestContextMiddleware (request id + timing + access log)
  → CORS / GZip
  → Router dependency:
        CurrentUser   → verify API-issued bearer token, build AuthenticatedUser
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
- reads `JWT_SECRET`, issuer, audience and session lifetime
- reads optional SMTP settings for password-reset delivery
- exposes capability flags (`database_configured`, `auth_configured`,
  `smtp_configured`, `groq_configured`)

Blank strings are treated as unset, so an example `.env` does not create false
positives. Production startup refuses to run without `JWT_SECRET`. Development
falls back to an ephemeral in-memory key.

### Authentication and authorisation

1. `POST /auth/register` hashes the password with Argon2id, inserts the account and
   profile in one transaction, and returns a signed token.
2. `POST /auth/login` verifies the password and updates `last_sign_in_at`.
3. The API signs an HS256 JWT with `sub`, `email`, `name`, `role`, `iss`, `aud`,
   `iat`, `exp` and `jti`.
4. The client sends `Authorization: Bearer <token>` on every request.
5. `app/core/security.py` verifies signature, issuer, audience, issued-at and
   expiry, then resolves the `sub` UUID.
6. Every query is scoped by `user_id`; ownership is enforced in the service/router.
   Neon is never queried from the browser, so there is no RLS layer to rely on.

Password resets use a random 32-byte token. Only its SHA-256 digest is stored, along
with an expiry. Requesting a new link replaces prior tokens; completing a reset
marks the token used. When SMTP is configured the link is emailed. In development
without SMTP, the link is logged and returned so the flow remains testable.

### Database access

- `app/db/session.py` lazily creates an async engine, tracks a session factory and
  handles disposal at shutdown.
- `DATABASE_URL` is the Neon pooled URL; schema changes use the direct
  `DATABASE_URL_UNPOOLED` URL outside the API.
- `init_db()` only creates tables when explicitly enabled (`AUTO_CREATE_TABLES`);
  production uses Alembic (`backend/migrations`) for triggers, indexes and checks.
- If no database is configured, `DbSession` raises `DatabaseUnavailableError`,
  which the app factory converts to a consistent `503` payload.
- `profiles.id` is a foreign key to `users.id`; child tables cascade from the
  profile. Accounts and application data live in one database.
- Models use a `JSON().with_variant(JSONB, "postgresql")` type so the same ORM code
  works against PostgreSQL in production and SQLite in tests.

### Service layer

| Service | Responsibility |
| --- | --- |
| `auth_service` | Register, authenticate, change/reset passwords, reset tokens. |
| `email_service` | Optional SMTP delivery for password-reset links. |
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
| `400` | Invalid input or an incorrect current password. |
| `401` | Missing/invalid/expired token or bad credentials. |
| `404` | Resource not found or not owned by the caller. |
| `409` | Email already registered. |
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
  participant A as FastAPI
  participant P as Neon PostgreSQL
  B->>A: POST /api/v1/auth/login {email, password}
  A->>P: select user by normalised email
  A->>A: verify Argon2 hash
  A->>P: update last_sign_in_at
  A-->>B: {access_token, expires_in, user}
  B->>B: store token + user in localStorage
  B->>A: GET /api/v1/profiles/me (Bearer token)
  A->>A: verify HS256 signature/issuer/audience/expiry
  A->>P: load profile scoped to sub
  A-->>B: profile JSON
```

### Password reset

1. `POST /auth/forgot-password` always returns the same message.
2. For a known active account, the API creates a new token, stores its digest and
   expires any previous tokens.
3. With SMTP configured, the reset link is emailed. In development without SMTP,
   the link is logged and returned in the response.
4. `POST /auth/reset-password` validates the token hash, expiry and unused state,
   replaces the password hash, marks the token used and signs the user in.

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
- **Testing**: SQLite + real registration/login calls let the backend suite run
  without external services; the frontend mocks the auth client and API client.
- **Performance**: catalogue and scoring work is in-memory and synchronous; database
  work is async. Charts are code-split from the main bundle at build time.

---

## Extension points

- Replace the curated job catalogue with a live provider behind `job_service`.
- Use Alembic migrations (async engine, direct Neon URL) for every schema change.
- Introduce background jobs for email reminders and calendar notifications.
- Add server-side rate limiting and audit logging at the API gateway.
- Store resume originals in S3-compatible object storage if download/history is needed.
- Add refresh tokens or a session-revocation table for long-lived sessions.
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
Application secrets (`DATABASE_URL`, `JWT_SECRET`, SMTP credentials) come from a
root `.env` file at runtime and are passed only to the backend. The frontend build
receives only `VITE_API_BASE_URL`.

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
