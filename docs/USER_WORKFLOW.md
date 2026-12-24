# AI Career Compass — Complete End-to-End User Workflow

This document maps every user journey step to its actual frontend screen, backend endpoint, database operation, and Groq/RAG involvement.

---

## End-to-End User Journey Flowchart

```mermaid
flowchart TD
  Start([Visitor opens /]) --> Auth{Authenticated?}
  Auth -- No --> Reg[Register / Login]
  Reg --> Dash[Dashboard /app/dashboard]
  Auth -- Yes --> Dash
  Dash --> Resume[Upload Resume /app/resume]
  Resume --> ATS[ATS Score + Skills + Missing Sections]
  ATS --> Gaps[Skill Gap Analysis /app/skill-gap]
  Gaps --> Confirm[Confirm Skill Proficiencies]
  Confirm --> Roadmap[Generate Learning Roadmap /app/roadmap]
  Roadmap --> Calendar[Smart Calendar /app/calendar]
  Calendar --> Timetable[AI Timetable Generator]
  Timetable --> Study[Complete Tasks / Recover Missed]
  ATS --> Jobs[Job Matches & Tracker /app/jobs]
  Jobs --> Apply[Save / Apply / Track Interview]
  Apply --> Notes[In-App Notifications Bell]
  Study --> Notes
  Dash --> Chat[AI Career Assistant /app/assistant]
  Chat --> RAG[RAG Context + Citations + Resume Improver]
  Study --> Progress[Progress Analytics /app/progress]
  Apply --> Progress
  Dash --> Settings[Profile & Preferences /app/settings]
```

---

## Frontend → Backend → Database Sequence Diagram

```mermaid
sequenceDiagram
  actor User
  participant FE as React SPA
  participant API as FastAPI /api/v1
  participant DB as Neon PostgreSQL
  participant AI as Groq / RAG

  User->>FE: Register & Sign in
  FE->>API: POST /auth/register or /auth/login
  API->>DB: Insert/verify users & profiles
  API-->>FE: HS256 JWT + user
  User->>FE: Upload resume PDF/DOCX
  FE->>API: POST /resumes/analyze
  API->>DB: Save resumes + resume_files
  User->>FE: Confirm skills & generate roadmap
  FE->>API: PUT /planner/skills/assessments & POST /planner/roadmaps/generate
  API->>AI: Optional Groq structured plan
  API->>DB: Save skill_assessments, learning_roadmaps, roadmap_modules
  User->>FE: Generate AI Timetable
  FE->>API: POST /calendar/timetable/generate
  API->>AI: Optional Groq task priority suggestions
  API->>DB: Validate overlaps & save calendar_events + study_sessions + notifications
  User->>FE: Ask career chatbot
  FE->>API: POST /assistant/chat/stream
  API->>AI: RAG retrieval (pgvector) + Groq SSE
  API->>DB: Persist chat_messages
  API-->>FE: Grounded answer + [S1] citations
```

---

## Feature-by-Feature Workflow Table

| # | Step | User Action | Frontend Page | Backend API | DB Operation | Groq / RAG | Response |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Register & Login | Submit credentials | `/register`, `/login` | `POST /auth/register`, `POST /auth/login`, `GET /auth/me` | Write/read `users`, `profiles` | No | HS256 JWT + user object |
| 2 | Dashboard Access | Open home workspace | `/app/dashboard` | `GET /analytics/summary`, `GET /notifications` | Aggregate across resumes, jobs, apps, roadmaps, sessions, events, notifications | No | Live KPIs, charts, upcoming tasks |
| 3 | Resume Upload | Select PDF/DOCX/TXT/MD | `/app/resume` | `POST /resumes/analyze` | Insert `resumes` + `resume_files` | No | Upload receipt + analysis |
| 4 | Resume Parsing | Automatic on upload | `/app/resume` | `resume_service.extract_text()` | Persist `extracted_text` | No | Clean text (or `422` if invalid/image-only) |
| 5 | Resume Info Extraction | Automatic on upload | `/app/resume` | `resume_service.analyze_resume()` | Persist `analysis` JSONB | No | Contact flags, sections, keywords, detected skills |
| 6 | ATS Analysis | View score vs target role/JD | `/app/resume` (plus JD via `/app/assistant`) | `POST /resumes/analyze`, `POST /assistant/chat` | Read `profiles`, `resumes` | Chat uses RAG + Groq | Deterministic 0–100 ATS score & grade |
| 7 | Matching & Missing Skills | Inspect skill groups | `/app/resume`, `/app/skill-gap` | `GET /planner/skills/analysis` | Read `resumes`, `profiles`, `skill_assessments` | Optional Groq analysis | Matched, missing, unverified skill lists |
| 8 | Job Search & Recommendations | Filter/sort/paginate roles | `/app/jobs` | `GET /jobs/recommendations`, `POST /jobs/sync`, `POST /jobs/{id}/analyze-match` | Read/upsert `jobs`, cache `job_match_results` | Optional Groq match explanation | Ranked hybrid match cards |
| 9 | Save Jobs & Application Tracker | Bookmark & update status | `/app/jobs` | `POST/DELETE /jobs/{id}/save`, `GET/POST/PATCH/DELETE /applications` | Write `saved_jobs`, `applications`, `notifications` | No | Updated tracker + notification on status change |
| 10 | AI Career Chatbot | Send prompt / stream | `/app/assistant` | `POST /assistant/chat`, `POST /assistant/chat/stream` | Create/append `chat_conversations`, `chat_messages` | **Yes: RAG + Groq** (guided fallback) | Grounded Markdown reply + SSE stream |
| 11 | RAG Personalized Responses | Automatic when `use_rag=true` | `/app/assistant` | `GET /assistant/rag/status`, `POST /assistant/rag/reindex` | Sync/search `rag_document_chunks` (`pgvector`) | **Yes: Embeddings + pgvector** | Inline `[S1]`..`[S6]` citations & source cards |
| 12 | Skill Gap Analysis | Assess & confirm skills | `/app/skill-gap` | `GET /planner/skills/analysis`, `PUT /planner/skills/assessments` | Upsert `skill_assessments` | Optional Groq | Strong / Intermediate / Beginner / Missing counts + readiness % |
| 13 | Personalized Learning Roadmap | Configure role/hours/weeks & generate | `/app/roadmap` | `POST /planner/roadmaps/generate`, `PATCH .../topics/{key}`, `POST .../regenerate` | Write `learning_roadmaps`, `roadmap_modules`, `user_progress`, `notifications` | Optional Groq structured plan | Weekly timeline, dynamic priority adjustment, milestones |
| 14 | Course & Resource Recommendations | Search/filter catalog | `/app/roadmap` (Explorer tab) | `GET /planner/courses` | Read `courses` (`101` verified rows) | No (strictly DB-verified URLs) | Verified docs, free courses, YouTube, tutorials, projects |
| 15 | Calendar & Study Scheduling | Create/drag/resize/AI timetable/recover | `/app/calendar` | `/calendar/events*`, `/calendar/preferences`, `/calendar/sessions`, `/calendar/timetable/*`, `/calendar/reminders` | Write `calendar_events`, `study_sessions`, `user_preferences`, `notifications` | AI Timetable uses optional Groq + deterministic overlap check | FullCalendar Day/Week/Month/List + `.ics` export |
| 16 | Progress Tracking & Analytics | View trends & funnels | `/app/progress` | `GET /analytics/summary` | Aggregate all career tables | No | ATS trend, weekly productivity, interview funnel, skill mix |
| 17 | Profile & Account Settings | Update profile, password, theme, delete account | `/app/settings` | `GET/PATCH /profiles/me`, `POST /auth/change-password`, `DELETE /auth/me` | Update/cascade `profiles`, `users` | No | Saved settings / account deletion |

---

## Status of Incomplete or Optional Features

- **Outbound email notifications / password reset emails:** **PARTIALLY IMPLEMENTED** — SMTP client exists (`email_service.py`), requires configuring `SMTP_HOST`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM`. In-app notifications are fully implemented.
- **External job feed sync (Adzuna):** **OPTIONAL** — Curated (`12` roles), Remotive, and Arbeitnow work without keys; Adzuna requires `ADZUNA_APP_ID` / `ADZUNA_APP_KEY`.
- **Direct resume-vs-JD ATS numeric re-score page:** **PARTIALLY IMPLEMENTED** — Resume Analyzer scores against profile role/skills; comparing against a pasted JD is handled via AI Career Assistant (`/app/assistant`).
- **Cloud deployment URLs:** Configs ready (`frontend/vercel.json`, `render.yaml`, `backend/railway.json`), **not yet deployed** from this local machine.
