# API reference

Base URL (local): `http://localhost:8000/api/v1`

Interactive docs: `http://localhost:8000/docs` (Swagger UI) and `/redoc`.

All endpoints except health probes and the register/login/reset routes require a
valid bearer token issued by this API:

```http
Authorization: Bearer <access-token>
```

Responses are JSON. Errors follow FastAPI's `{"detail": ...}` shape; some
operational errors add a `code`, e.g. `{"detail": "...", "code": "database_unavailable"}`.

Accounts, profiles, resumes, roadmaps and calendar events are all persisted in
**Neon PostgreSQL**. The API verifies the bearer token on every protected request.

| Status | Meaning |
| --- | --- |
| `400` | Bad request (e.g. empty upload or wrong current password). |
| `401` | Missing, invalid or expired token, or bad credentials. |
| `404` | Resource missing or not owned by the caller. |
| `409` | Email address already registered. |
| `413` | Resume too large. |
| `415` | Unsupported resume type. |
| `422` | Validation failure or unreadable document. |
| `503` | Database not configured. |

---

## Health and meta

These live outside the versioned prefix.

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/` | No | Service name, version, docs links. |
| `GET` | `/health` | No | Full component health. |
| `GET` | `/health/live` | No | Cheap liveness probe. |
| `GET` | `/metrics` | No | Prometheus text exposition metrics. |
| `GET` | `/api/v1/health` | No | Same payload as `/health`. |
| `GET` | `/api/v1/health/live` | No | Same payload as `/health/live`. |
| `GET` | `/api/v1/health/metrics` | No | JSON metrics summary. |

`GET /health` example:

```json
{
  "status": "ok",
  "service": "AI Career Compass API",
  "version": "0.1.0",
  "environment": "development",
  "timestamp": "2026-01-01T10:00:00Z",
  "components": {
    "database": {
      "status": "connected",
      "message": "Database reachable",
      "configured": true
    },
    "authentication": {
      "status": "configured",
      "message": "Email/password accounts with signed API tokens",
      "configured": true
    },
    "ai_assistant": {
      "status": "guided",
      "message": "Using the built-in guided career advisor",
      "configured": false
    }
  }
}
```

`status` is `ok` only when the database is connected **and** auth is configured;
otherwise it is `degraded`.

---

## Auth

All auth routes live under `/api/v1/auth`. Tokens are HS256 JWTs signed by this API;
passwords are hashed with Argon2id before storage.

### `POST /auth/register`

Creates an account and its profile, then returns a session. No auth header needed.

```json
{
  "email": "ada@example.com",
  "password": "CorrectHorse123!",
  "full_name": "Ada Lovelace"
}
```

`201 Created`:

```json
{
  "access_token": "<jwt>",
  "token_type": "bearer",
  "expires_in": 604800,
  "user": {
    "id": "11111111-1111-1111-1111-111111111111",
    "email": "ada@example.com",
    "full_name": "Ada Lovelace",
    "role": "authenticated",
    "created_at": "2026-01-01T10:00:00Z",
    "last_sign_in_at": null
  }
}
```

Duplicate emails return `409`. Email matching is case-insensitive.

### `POST /auth/login`

```json
{ "email": "ada@example.com", "password": "CorrectHorse123!" }
```

Returns the same token payload as registration. Wrong credentials return `401` with
`{"detail": "Incorrect email or password."}`.

### `GET /auth/me`

Returns the current account. Requires `Authorization: Bearer <token>`.

```json
{
  "id": "11111111-1111-1111-1111-111111111111",
  "email": "ada@example.com",
  "full_name": "Ada Lovelace",
  "role": "authenticated",
  "created_at": "2026-01-01T10:00:00Z",
  "last_sign_in_at": "2026-01-02T10:00:00Z"
}
```

### `POST /auth/logout`

Returns `204`. Tokens are stateless, so this is a stable client-side sign-out target;
the client discards the token.

### `POST /auth/change-password`

Requires a bearer token.

```json
{ "current_password": "CorrectHorse123!", "new_password": "BrandNewPassword123!" }
```

Returns `{"message": "Password updated."}`. A wrong current password returns `400`.

### `POST /auth/forgot-password`

```json
{ "email": "ada@example.com" }
```

Always returns `202` and a generic message so account existence is not revealed.
When SMTP is configured the reset link is emailed. In development without SMTP, the
response also includes `reset_token` and `reset_url` so the flow can be completed.

### `POST /auth/reset-password`

```json
{ "token": "<reset token>", "new_password": "ResetPassword123!" }
```

Validates the single-use token, updates the password, marks the token used and
returns a new session (same payload as login). Invalid or expired tokens return
`400`.

### `DELETE /auth/me`

Permanently deletes the signed-in user account and cascades through `profiles`,
`resumes`, `resume_files`, `roadmaps` and `calendar_events`. Returns `204 No Content`.

---

## Profile

### `GET /profiles/me`

Returns the profile for the current user, creating a default row on first access
(requires a database).

```json
{
  "id": "11111111-1111-1111-1111-111111111111",
  "email": "ada@example.com",
  "full_name": "Ada Lovelace",
  "headline": "Frontend engineer",
  "target_role": "Frontend Developer",
  "location": "Remote, India",
  "bio": "Building accessible interfaces.",
  "avatar_url": null,
  "skills": ["React", "TypeScript", "SQL"],
  "created_at": "2026-01-01T10:00:00Z",
  "updated_at": "2026-01-02T10:00:00Z"
}
```

### `PATCH /profiles/me`

Partial update. Only provided fields change.

```json
{
  "full_name": "Ada Lovelace",
  "target_role": "Frontend Developer",
  "skills": ["React", "TypeScript", "SQL"]
}
```

Validation:

- text lengths match the schema (name 120, headline 160, bio 2000)
- `avatar_url` must be `http(s)://` or `null`
- skills are trimmed, de-duplicated case-insensitively, capped at 50 items and
  80 characters each

---

## Resumes

### `POST /resumes/analyze`

`multipart/form-data` with a single field named `file`.

- Allowed extensions: `.pdf`, `.docx`, `.txt`, `.md`
- Maximum size: `MAX_RESUME_SIZE_MB` (default 5 MB)
- The file is parsed in memory; the original is not stored

```bash
curl -X POST http://localhost:8000/api/v1/resumes/analyze \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@resume.pdf"
```

Response:

```json
{
  "id": "22222222-2222-2222-2222-222222222222",
  "filename": "resume.pdf",
  "analyzed_at": "2026-01-01T10:00:00Z",
  "persisted": true,
  "analysis": {
    "ats_score": 78,
    "grade": "Strong",
    "summary": "Clear structure with room to sharpen impact statements.",
    "sections": [{ "name": "Experience", "present": true }],
    "skills": {
      "detected": ["React", "TypeScript", "SQL"],
      "matched": ["React", "TypeScript"],
      "missing": ["Testing"]
    },
    "strengths": ["Clear section headings", "Contact details present"],
    "suggestions": ["Quantify outcomes in your most recent role"],
    "stats": {
      "word_count": 430,
      "character_count": 2810,
      "estimated_pages": 1.0,
      "has_email": true,
      "has_phone": false,
      "has_links": true
    },
    "keywords": ["React", "TypeScript", "SQL"]
  }
}
```

When no database is configured the analysis is still returned with `id: null` and
`persisted: false`.

### `GET /resumes/history`

Returns the current user's analyses, newest first.

```json
{
  "items": [
    {
      "id": "22222222-2222-2222-2222-222222222222",
      "filename": "resume.pdf",
      "ats_score": 78,
      "created_at": "2026-01-01T10:00:00Z",
      "analysis": { "...": "same shape as above" }
    }
  ],
  "total": 1
}
```

### `GET /resumes/{resume_id}`

Returns one analysis (same item shape). `404` if it does not exist or belongs to
another user.

### `DELETE /resumes/{resume_id}`

`204 No Content` on success. `404` if not found/owned.

### `GET /resumes/{resume_id}/download`

Streams the original uploaded resume bytes with `Content-Disposition: attachment`
when stored in `resume_files`. Returns `404` if the resume or file is missing.

---

## Jobs & Application Tracker

### `GET /jobs/recommendations` (and `GET /jobs`)

Search, filter, sort, paginate, and rank jobs using the hybrid matching engine
(rule-based skills 55%, semantic resume/responsibility similarity 20%, experience
compatibility 15%, education compatibility 10%).

| Query | Type | Default | Notes |
| --- | --- | --- | --- |
| `search` | string | — | Case-insensitive search across title, company, location, description, and skills. |
| `role` | string | — | Role/category filter. |
| `company` | string | — | Company name filter. |
| `location` | string | — | Location filter. |
| `work_mode` | `remote` \| `hybrid` \| `onsite` | — | Work arrangement filter. |
| `level` | `entry` \| `mid` \| `senior` | — | Experience level filter. |
| `remote` | boolean | `false` | Legacy remote-only filter. |
| `skills` | string | profile + resume skills | Comma-separated candidate skills override for scoring. |
| `skill_filter` | string | — | Filter jobs that require or prefer any listed skill. |
| `source` | `all` \| `curated` \| `live` \| `arbeitnow` \| `adzuna` \| `external_feed` | `curated` | Job feed source (falls back to curated if live is unreachable). |
| `sort_by` | `match` \| `recent` \| `salary` \| `company` | `match` | Sort field. |
| `sort_order` | `asc` \| `desc` | `desc` | Sort direction. |
| `page` | int (1–500) | `1` | Page number. |
| `page_size` | int (1–50) | `20` | Items per page (falls back to `limit` if omitted). |
| `include_ai` | boolean | `false` | Optionally enrich top results with Groq contextual analysis. |

Response includes `jobs[]`, `total`, `page`, `page_size`, `total_pages`,
`profile_skills`, `generated_at`, `disclaimer`, `source`, and `available_sources`.
Each job includes `match_score`, `match_label`, `matched_skills`, `missing_skills`,
`experience_compatibility`, `education_compatibility`, `recommendation_explanation`,
`score_breakdown`, `ai_analysis`, `ai_enhanced`, `is_saved`, and `application_status`.

### `POST /jobs/sync`

Syncs normalized jobs from enabled provider adapters (`curated`, `live`/Remotive,
`arbeitnow`, optional `adzuna` / `external_feed`) into the Neon `jobs` table,
deduplicating on `(source, external_id)`.

### `GET /jobs/{job_id}`

Returns full job details and hybrid compatibility analysis (using cached
`job_match_results` when up to date).

### `POST /jobs/{job_id}/analyze-match`

Runs or refreshes hybrid + Groq contextual match analysis (`{"refresh_ai": true}`)
and stores the structured explanation in `job_match_results`. Falls back cleanly to
the deterministic hybrid explanation when Groq is unconfigured or unavailable.

### `GET /jobs/saved`, `POST /jobs/{job_id}/save`, `DELETE /jobs/{job_id}/save`

Manage the signed-in user's saved job shortlist (`saved_jobs`, strictly user-scoped).

### `GET /applications`, `POST /applications`, `PATCH /applications/{application_id}`, `DELETE /applications/{application_id}`

Manage the signed-in user's job application tracker (`applications`, strictly user-scoped):
- Valid statuses: `saved`, `applied`, `interviewing`, `selected`, `rejected`.
- Supports `notes`, `applied_at`, `interview_date`, `clear_interview_date`, and status filtering via `?status=`.
- `GET /applications` returns `items`, `total`, and `summary` counts per status.

---

## Skills

### `GET /skills/roles`

```json
{
  "roles": [
    {
      "slug": "frontend-developer",
      "name": "Frontend Developer",
      "description": "Build accessible, performant interfaces.",
      "core_skills": ["HTML/CSS", "JavaScript", "React"],
      "advanced_skills": ["TypeScript", "Testing"],
      "tools": ["Git", "Figma", "Vite"]
    }
  ],
  "total": 1
}
```

### `GET /skills/gap`

| Query | Type | Required | Notes |
| --- | --- | --- | --- |
| `role` | string | Yes | Role name or slug from `/skills/roles`. |
| `skills` | string | No | Comma-separated override; defaults to profile skills. |

`404` when the role is unknown.

```json
{
  "role": { "...": "RoleSummary" },
  "readiness_score": 62,
  "matched_skills": ["HTML/CSS", "JavaScript", "React"],
  "strengths": ["HTML/CSS", "JavaScript", "React"],
  "gaps": [
    {
      "skill": "TypeScript",
      "importance": "advanced",
      "priority": "high",
      "resources": [
        {
          "title": "TypeScript Handbook",
          "url": "https://www.typescriptlang.org/docs/handbook/intro.html",
          "type": "docs"
        }
      ]
    }
  ],
  "recommended_focus": ["TypeScript fundamentals", "Testing"],
  "next_steps": ["Build one typed project", "Add tests to an existing repo"]
}
```

---

## Assistant

### `POST /assistant/chat`

```json
{
  "message": "What should I learn next?",
  "history": [
    { "role": "user", "content": "I want to become a frontend developer." },
    { "role": "assistant", "content": "Start with HTML, CSS and JavaScript." }
  ],
  "context": {
    "target_role": "Frontend Developer",
    "skills": ["HTML/CSS", "JavaScript"],
    "recent_resume_score": 71
  }
}
```

Limits: `message` ≤ 2000 chars, each history item ≤ 4000 chars, history ≤ 20
items (the service uses the last 10), skills ≤ 50.

Response:

```json
{
  "reply": "Next, go deep on TypeScript and testing…",
  "mode": "guided",
  "suggested_prompts": [
    "Build me a 4-week plan",
    "How do I improve my resume?"
  ],
  "disclaimer": "Guidance is educational and not a guarantee of hiring outcomes."
}
```

`mode` is `ai` when `GROQ_API_KEY` is configured, otherwise `guided`. Send prior
turns **before** the current message in `history`.

### `POST /assistant/chat/stream`

Same request body as `POST /assistant/chat`, returning `text/event-stream` SSE
events (`meta`, `delta`, `done`) for progressive token rendering.

---

## Roadmaps

### `POST /roadmaps/generate`

```json
{
  "target_role": "Frontend Developer",
  "current_skills": ["HTML/CSS", "JavaScript"],
  "hours_per_week": 6
}
```

- `target_role` 1–120 chars
- `current_skills` up to 50 items; when empty the profile skills are used
- `hours_per_week` 1–40 (default 6)

Response (`RoadmapOut`):

```json
{
  "id": "33333333-3333-3333-3333-333333333333",
  "target_role": "Frontend Developer",
  "summary": "A six-week plan focused on TypeScript, testing and portfolio proof.",
  "stages": [
    {
      "id": "stage-1",
      "title": "TypeScript foundations",
      "duration": "Week 1–2",
      "focus": ["TypeScript"],
      "tasks": [
        { "id": "task-1-1", "title": "Complete the TypeScript handbook", "completed": false }
      ],
      "resources": [
        {
          "title": "TypeScript Handbook",
          "url": "https://www.typescriptlang.org/docs/handbook/intro.html",
          "type": "docs"
        }
      ]
    }
  ],
  "total_tasks": 1,
  "completed_tasks": 0,
  "progress_pct": 0,
  "created_at": "2026-01-01T10:00:00Z",
  "updated_at": "2026-01-01T10:00:00Z",
  "persisted": true
}
```

Without a database, `id`/timestamps are `null` and `persisted` is `false`; the
generated plan is still usable as a preview.

### `GET /roadmaps`

| Query | Type | Default | Notes |
| --- | --- | --- | --- |
| `limit` | int (1–50) | `10` | Ordered by `updated_at` desc. |

```json
{ "items": ["...RoadmapOut"], "total": 1 }
```

### `GET /roadmaps/latest`

Returns the most recently updated roadmap. `404` when the user has none.

### `PATCH /roadmaps/{roadmap_id}/tasks/{task_id}`

```json
{ "completed": true }
```

Returns the updated roadmap with recomputed progress. `404` for an unknown roadmap
or task.

### `DELETE /roadmaps/{roadmap_id}`

`204 No Content`. `404` if not found/owned.

---

## Calendar

### `GET /calendar/events`

| Query | Type | Notes |
| --- | --- | --- |
| `start` | `YYYY-MM-DD` | Inclusive lower bound. |
| `end` | `YYYY-MM-DD` | Inclusive upper bound; must be ≥ `start` (else `422`). |

Ordered by date, then start time, then creation time.

```json
{
  "items": [
    {
      "id": "44444444-4444-4444-4444-444444444444",
      "title": "Practice STAR answers",
      "description": "Three behavioural questions",
      "event_date": "2026-01-05",
      "start_time": "18:00:00",
      "end_time": "19:00:00",
      "event_type": "interview",
      "completed": false,
      "created_at": "2026-01-01T10:00:00Z",
      "updated_at": "2026-01-01T10:00:00Z"
    }
  ],
  "total": 1
}
```

### `POST /calendar/events`

Returns `201` with the created event.

```json
{
  "title": "Practice STAR answers",
  "description": "Three behavioural questions",
  "event_date": "2026-01-05",
  "start_time": "18:00:00",
  "end_time": "19:00:00",
  "event_type": "interview",
  "completed": false
}
```

`event_type` is one of `learning`, `interview`, `application`, `networking`,
`other`. Times are optional, but when both are present `end_time` must be ≥
`start_time` (`422` otherwise).

### `PATCH /calendar/events/{event_id}`

Partial update. Common use: `{ "completed": true }`. Merged values are re-validated
for time order.

### `DELETE /calendar/events/{event_id}`

```json
{ "message": "Event deleted" }
```

`404` if not found/owned.

### `GET /calendar/reminders`

Returns upcoming uncompleted events with `reminder_minutes` configured within
`horizon_hours` (1–720, default `168`), including `starts_at`, `remind_at`, `due`,
and `minutes_until_start`.

### `GET /calendar/events/export.ics`

Exports all of the caller's calendar events as a standard RFC 5545 `.ics` file
(`text/calendar`), including `VALARM` triggers for events with `reminder_minutes`.

---

## Analytics

### `GET /analytics/summary`

Single dashboard payload. Requires a database.

```json
{
  "profile_completion": 70,
  "skills_tracked": 5,
  "target_role": "Frontend Developer",
  "resume": {
    "count": 3,
    "best_score": 81,
    "latest_score": 78,
    "latest_at": "2026-01-08T10:00:00Z"
  },
  "roadmap": {
    "active": true,
    "target_role": "Frontend Developer",
    "total_tasks": 12,
    "completed_tasks": 4,
    "progress_pct": 33
  },
  "calendar": {
    "upcoming_count": 2,
    "next_event": { "...": "CalendarEventOut" }
  },
  "activity": [
    {
      "label": "W1",
      "start_date": "2025-11-17",
      "resumes": 1,
      "events": 2,
      "roadmaps": 0,
      "total": 3
    }
  ],
  "ats_trend": [
    { "label": "Jan 2", "score": 71, "date": "2026-01-02T10:00:00Z" }
  ],
  "skill_breakdown": [{ "category": "Frontend", "count": 3 }],
  "recommendations": ["Analyse an updated resume after your next project."],
  "generated_at": "2026-01-09T10:00:00Z"
}
```

`activity` covers the last eight weeks. `ats_trend` contains up to the ten most
recent resume scores ordered oldest to newest.

---

## AI Career Assistant, RAG & Resume Improver (Week 4)

All endpoints require a valid bearer token and strictly isolate data by `user_id`.

| Method | Path | Description |
| --- | --- | --- |
| `POST` | `/assistant/chat` | Send a grounded chat message (auto-creates/appends conversation, runs RAG, tracks token usage). |
| `POST` | `/assistant/chat/stream` | Stream a grounded chat reply over SSE (`meta`, `delta`, `done` events). |
| `GET` | `/assistant/conversations` | List the authenticated user's conversations with message counts. |
| `POST` | `/assistant/conversations` | Create a new conversation. |
| `GET` | `/assistant/conversations/{id}` | Retrieve a conversation and its full message history (`404` if not owned). |
| `PATCH` | `/assistant/conversations/{id}` | Rename a conversation owned by the user. |
| `DELETE` | `/assistant/conversations/{id}` | Delete a conversation and cascade all messages. |
| `POST` | `/assistant/resume-improve` | Improve a selected resume section (`rewrite`, `grammar`, `achievement`, `keywords`, `project`) without fabricating facts. |
| `GET` | `/assistant/rag/status` | Report active vector store backend (`pgvector` or `json_sql`), embedding config, and indexed chunk count. |
| `POST` | `/assistant/rag/reindex` | Rebuild the authenticated user's RAG vector index. |
| `POST` | `/assistant/rag/search` | Run semantic RAG retrieval scoped to the authenticated user. |
| `GET` | `/assistant/context-jobs` | Return saved, recommended, and tracked jobs for job comparison context. |

---

## Smart Calendar, AI Timetable, Preferences & Notifications (Week 6)

All endpoints require a valid bearer token and enforce strict `user_id` ownership checks.

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/calendar/events` | List events with optional `start`, `end`, and `status` filters. |
| `POST` | `/calendar/events` | Create an event with deterministic overlap checking (`409` on conflict unless `check_conflicts=false`). |
| `PATCH` | `/calendar/events/{id}` | Edit, complete, lock, or update status (synchronizes linked `study_sessions`). |
| `POST` | `/calendar/events/{id}/reschedule` | Reschedule/drag-drop with deterministic conflict validation (`409` on overlap). |
| `DELETE` | `/calendar/events/{id}` | Delete an event owned by the user. |
| `GET` / `PUT` | `/calendar/preferences` | Read or update IANA timezone, daily/weekly study hours, preferred days/window, session/break length, and reminders. |
| `GET` / `POST` / `PATCH` | `/calendar/sessions` | List, create (conflict-checked), and update linked study sessions. |
| `POST` | `/calendar/timetable/generate` | Generate a conflict-free study timetable from roadmap, skill priorities, preferences, deadlines & existing events (Groq-assisted with deterministic fallback). |
| `POST` | `/calendar/timetable/recover-missed` | Reschedule overdue/missed tasks into the next conflict-free slots. |
| `GET` | `/calendar/reminders` | Timezone-aware upcoming reminders. |
| `GET` | `/calendar/events/export.ics` | Download iCalendar (`.ics`) export. |
| `GET` | `/notifications` | List in-app notifications (auto-syncs upcoming tasks & missed deadlines when `sync=true`). |
| `POST` | `/notifications/sync` | Trigger upcoming/missed deadline notification sync. |
| `POST` | `/notifications/read-all` | Mark all notifications as read. |
| `PATCH` | `/notifications/{id}/read` | Mark a single notification read/unread. |
| `DELETE` | `/notifications/{id}` | Delete a notification. |
| `GET` | `/health/ready` | Readiness probe returning `200` only when DB is connected and auth is configured (`503` otherwise). |

Rate limits return `429 Too Many Requests` with `Retry-After` and `X-RateLimit-*` headers.

---

## Typical client flow

```text
POST /auth/login (or /auth/register)
  → GET /auth/me                     (revalidate stored session)
  → GET /profiles/me
  → GET /analytics/summary            (dashboard)
  → POST /resumes/analyze             (upload)
  → GET /jobs/recommendations
  → GET /skills/gap?role=...
  → POST /roadmaps/generate
  → PATCH /roadmaps/{id}/tasks/{task}
  → GET/POST/PATCH/DELETE /calendar/events
  → POST /assistant/chat
```
