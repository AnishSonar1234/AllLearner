# Week 2 Report — AI Career Compass

**Scope:** Toolchain upgrade, a real migrations runner, container images, and
continuous integration on top of the Week 1 foundation.

**Status:** Complete and verified locally.

---

## 1. Executive summary

Week 1 delivered the product; Week 2 makes it shippable. The frontend now runs on
the current Vite/Vitest line with **zero audited vulnerabilities** (including dev
dependencies). The schema is managed by **Alembic** instead of manual SQL, both
services have production-style **Docker images**, and **GitHub Actions** runs the
full quality gate on every push and pull request.

No product behaviour changed. All Week 1 tests still pass, and coverage grew by
four tests around the migration SQL splitter.

---

## 2. What was delivered

| Area | Change |
| --- | --- |
| Frontend toolchain | Vite 5 → **8.4.2** (Rolldown), Vitest 2 → **5.1.2**, plugin-react 4 → **6.3.1**, jsdom 25 → **31.2.0**. |
| Build config | Migrated object `manualChunks` to Rolldown's `codeSplitting.groups`; replaced `__dirname` with `import.meta.dirname`. |
| Migrations | Added Alembic 1.20 with an async `env.py` and initial revision; the revision wraps the reviewed SQL file statement-by-statement. |
| Docker | Multi-stage frontend image (Node 24 → nginx 1.29), non-root backend image (Python 3.13), health checks, `.dockerignore` files. |
| Compose | `docker-compose.yml` with API + web, health-gated startup and a one-shot `migrate` profile. |
| CI | `.github/workflows/ci.yml` with backend, frontend, migrations and Docker jobs. |
| Docs | README, architecture and database docs updated; root `.env.example` for Compose. |

---

## 3. Toolchain upgrade

The Week 1 report flagged Vite 5 / Vitest 2 development-tool advisories and
scheduled a dedicated upgrade. That upgrade is now done:

- `npm audit` reports **0 vulnerabilities** across the whole dependency tree, not
  only production.
- Vitest 5 requires Node **22.12+**; CI pins Node 24 and the README states the new
  minimum.
- Vite 8 bundles with Rolldown. The old object form of `manualChunks` is not
  supported, so chunking moved to `codeSplitting.groups` with explicit vendor
  groups (React, charts, Supabase, Radix). The production build keeps the same
  four vendor chunks plus the app entry.
- Type-check, tests and build are unchanged from the caller's perspective.

---

## 4. Migrations with Alembic

### Design

`backend/db/migrations/0001_initial_schema.sql` remains the authoritative DDL and
is still usable with `psql`. The Alembic revision reads that file and applies each
statement, preserving one source of truth.

A small splitter (`app/db/sql.py`) breaks the script on top-level semicolons while
ignoring semicolons inside:

- single-quoted strings,
- dollar-quoted `plpgsql` function bodies,
- line comments.

This is required because asyncpg rejects multi-statement prepared queries. The
splitter has unit tests, including a check that the bundled schema file yields the
four table definitions and the trigger function.

### Configuration

- `ALEMBIC_DATABASE_URL` takes precedence; otherwise the application
  `DATABASE_URL` is used and normalised by the existing settings validator.
- `alembic.ini` stores no credentials.
- CI applies, rolls back and re-applies the migration against PostgreSQL 17.

---

## 5. Containerisation

### Backend (`backend/Dockerfile`)

- Python 3.13 slim, runtime requirements only.
- Non-root `app` user.
- `uvicorn` with proxy headers on port 8000.
- `HEALTHCHECK` probes `/health/live`.

### Frontend (`frontend/Dockerfile`, `frontend/nginx.conf`)

- Multi-stage: `npm ci` + Vite build, then nginx alpine.
- `VITE_API_BASE_URL` defaults to `/api/v1`; Supabase values are build args.
- nginx proxies `/api/` and `/health` to `backend:8000`, serves hashed assets with
  immutable caching, applies security headers and falls back to `index.html` for
  client-side routes.

### Compose (`docker-compose.yml`)

- API + web services with restart policies and health-gated startup.
- `--profile tools` migration service (`alembic upgrade head`).
- Runtime secrets come from a git-ignored root `.env`; only the public Supabase
  anon key reaches the frontend build.

---

## 6. Continuous integration

`.github/workflows/ci.yml` runs on pushes to `main`, pull requests and manual
dispatch, with concurrency cancellation:

| Job | Steps |
| --- | --- |
| Backend | Python 3.13, pip cache, Ruff, pytest. |
| Frontend | Node 24, npm cache, `npm ci`, type-check, Vitest, production build. |
| Migrations | PostgreSQL 17 service, upgrade → downgrade → upgrade. |
| Docker | Buildx build of both images (no push). |

No repository secrets are required.

---

## 7. Verification

| Check | Command | Result |
| --- | --- | --- |
| Backend tests | `python -m pytest` | **31 passed** |
| Backend lint | `python -m ruff check .` | **All checks passed** |
| Frontend type-check | `npm run typecheck` | **Passed** |
| Frontend tests | `npm run test` | **7 passed** |
| Production build | `npm run build` | **Passed** (Vite 8 / Rolldown) |
| Dependency audit | `npm audit` | **0 vulnerabilities** |
| Compose config | `docker compose config --quiet` | **Valid** |
| Backend image | `docker build backend` | **Built** |
| Frontend image | `docker build frontend` | **Built** |
| Migration upgrade | `alembic upgrade head` on PostgreSQL 17.12 | **Applied**; 4 tables + `alembic_version`, 4 triggers, checks and indexes present |
| Migration rollback | `alembic downgrade base` | **Applied**; 0 application tables remain |
| Migration re-apply | `alembic upgrade head` | **Applied** |
| Container smoke test | API + nginx containers against a live PostgreSQL | `/health` 200, `/` 200, `/dashboard` SPA fallback 200, proxied `/api` returns 401 without a token |

The CI workflow itself was validated by parsing the YAML and by reproducing every
job locally; it has not yet executed on GitHub from this environment.

---

## 8. Notes and trade-offs

- **Migrations are hand-authored, not autogenerated.** The initial revision
  intentionally mirrors the reviewed SQL (triggers, check constraints, indexes)
  rather than the ORM metadata. Running `alembic check` therefore reports expected
  differences in column types/defaults and index names. Future revisions should be
  generated against this baseline.
- **The Supabase anon key is a build arg.** Docker BuildKit warns about secrets in
  `ARG`/`ENV`; the anon key is public by design and the service-role key is never
  passed to the frontend. The warning is expected.
- **nginx resolves the `backend` upstream at startup.** Compose starts the web
  container only after the API is healthy, so this is safe. Running the image alone
  requires a reachable `backend` host.
- **Local migration verification used Docker.** PostgreSQL 17.12 was started in a
  container for the upgrade/downgrade cycle; Neon credentials were not available.

---

## 9. Next steps

1. **Live services:** apply `alembic upgrade head` to Neon and exercise
   sign-up → profile write → resume save against real Supabase Auth.
2. **Deployment target:** publish the images and set runtime secrets, health-check
   paths and CORS origins per environment.
3. **Observability:** add error tracking and metrics; structured request logs and
   health checks are the current surface.
4. **Product depth:** live job feed, resume file storage, calendar reminders and
   assistant streaming.
5. **Browser tests:** add Playwright once live credentials exist, then wire it into
   CI.

---

## 10. Bottom line

The Week 1 foundation is now upgraded, reproducible and CI-checked. Schema changes
go through Alembic, both services build as containers, and the full test/lint/build
gate runs automatically. The remaining work is deployment and live-service
verification, not missing engineering.
