# Production Deployment Guide

AI Career Compass deploys as three managed components:

- **Frontend:** Vercel (`frontend/`, Vite SPA)
- **Backend:** Render (`render.yaml`) **or** Railway (`backend/railway.json`)
- **Database:** Existing **Neon PostgreSQL** instance (pooled URL for runtime, direct URL for Alembic migrations)

> Never commit `.env` files, API keys, JWT secrets, or Neon connection strings to Git.

---

## 1. Neon PostgreSQL Setup

1. Use the existing Neon project — do **not** introduce a second primary database.
2. Obtain both connection strings from the Neon dashboard:
   - **Pooled URL** (`-pooler` hostname) → set as `DATABASE_URL` on Render/Railway.
   - **Direct (unpooled) URL** → set as `ALEMBIC_DATABASE_URL` for running migrations safely.
3. Connection pooling settings (configured in `backend/app/db/session.py`):
   - `DB_POOL_SIZE=5`
   - `DB_MAX_OVERFLOW=5`
   - `DB_POOL_RECYCLE_SECONDS=1800`
   - `DB_POOL_TIMEOUT_SECONDS=30`
   - `DB_STATEMENT_CACHE_SIZE=0` *(required for PgBouncer transaction pooling with `asyncpg`)*

### Safe Migration Procedure (Run Before Deploying New Backend Version)

```bash
cd backend
export ALEMBIC_DATABASE_URL="postgresql://neondb_owner:<password>@<direct-host>/neondb?sslmode=require"
alembic current
alembic upgrade head
```

Verify schema tables exist:
- Week 1–4: `users`, `password_reset_tokens`, `profiles`, `resumes`, `resume_files`, `roadmaps`, `calendar_events`, `jobs`, `saved_jobs`, `applications`, `job_match_results`, `chat_conversations`, `chat_messages`, `rag_document_chunks`
- Week 5 (`0006`): `courses`, `skill_assessments`, `learning_roadmaps`, `roadmap_modules`, `user_progress`
- Week 6 (`0007`): `user_preferences`, `study_sessions`, `notifications`, plus extended columns on `calendar_events`

---

## 2. Backend Deployment — Option A: Render (Recommended Blueprint)

1. Push the repository to GitHub.
2. In Render Dashboard → **New → Blueprint** → select the repository.
3. Render automatically reads [`render.yaml`](../render.yaml):
   - Root directory: `backend`
   - Build command: `pip install -r requirements.txt`
   - Pre-deploy command: `alembic upgrade head`
   - Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT --proxy-headers`
   - Health check path: `/health/live`
4. Fill in the secret environment variables marked `sync: false`:

| Variable | Example / Notes |
| --- | --- |
| `DATABASE_URL` | Neon **pooled** PostgreSQL URL |
| `ALEMBIC_DATABASE_URL` | Neon **direct** PostgreSQL URL |
| `JWT_SECRET` | Generate with `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `CORS_ORIGINS` | `https://your-app.vercel.app` (exact origin, no trailing slash) |
| `FRONTEND_URL` | `https://your-app.vercel.app` |
| `GROQ_API_KEY` | Groq API key (`gsk_...`) |
| `GROQ_MODEL` | `openai/gpt-oss-120b` |

5. Verify health after deploy:
   - `GET https://<render-url>/health/live` → `200 {"status":"alive"}`
   - `GET https://<render-url>/health/ready` → `200 {"status":"ok"}`

---

## 3. Backend Deployment — Option B: Railway

1. Create a new Railway service pointing to the `backend/` directory.
2. Railway automatically detects [`backend/railway.json`](../backend/railway.json) and `backend/Dockerfile`.
3. Add the same environment variables listed above (plus `PORT` managed by Railway).
4. Railway runs `preDeployCommand: "alembic upgrade head"` before switching traffic to the new container and probes `/health/live`.

---

## 4. Frontend Deployment — Vercel

1. In Vercel Dashboard → **Add New Project** → import the GitHub repository.
2. Set **Root Directory** to `frontend`.
3. Vercel reads [`frontend/vercel.json`](../frontend/vercel.json) (Vite build + SPA rewrite + security headers).
4. Configure environment variable:
   - `VITE_API_BASE_URL=https://<your-backend-url>/api/v1`
5. Deploy and copy the resulting `https://<app>.vercel.app` URL into your backend's `CORS_ORIGINS` and `FRONTEND_URL`, then redeploy/restart the backend so CORS allows the frontend origin.

---

## 5. Production Verification Checklist

- [ ] `alembic current` matches `0007_smart_calendar_week6 (head)` on Neon.
- [ ] `GET /health/ready` returns `200` with `database: connected` and `authentication: configured`.
- [ ] Register & log in from the Vercel frontend without CORS errors.
- [ ] Upload a resume, view skill gaps, generate a roadmap, run AI Timetable Generator, and verify Calendar events persist across reloads.
- [ ] Verify Notification bell displays milestones, deadlines, and application status updates.
- [ ] Confirm `GROQ_API_KEY` and `DATABASE_URL` never appear in browser DevTools network payloads or bundles.
- [ ] Confirm `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `X-Request-ID` headers are present.
