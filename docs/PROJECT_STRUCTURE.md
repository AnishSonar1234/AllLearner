# Project Structure

```text
ai-career-compass/
├── .env.example                 # Root Docker/env template (no secrets)
├── .github/workflows/ci.yml     # CI: backend lint/test, frontend build/test, migrations, Docker
├── docker-compose.yml           # Local multi-container stack (API + web + migrate profile)
├── render.yaml                  # Render Blueprint for FastAPI backend
├── README.md                    # Main project overview & setup guide
├── FINAL_REPORT.md              # Week 6 completion report
├── LLM_EVAL_REPORT.md           # Live 23-case student-perspective LLM eval report
├── WEEK1_REPORT.md .. WEEK5_REPORT.md
│
├── backend/
│   ├── Dockerfile               # Python 3.13-slim non-root runtime container
│   ├── railway.json             # Railway deployment config
│   ├── alembic.ini              # Alembic migration config
│   ├── pyproject.toml           # Ruff & Pytest config
│   ├── requirements.txt         # Runtime deps (incl. tzdata>=2024.1)
│   ├── requirements-dev.txt     # Dev/test/lint deps
│   ├── db/migrations/           # Authoritative SQL DDL (0001..0007)
│   ├── migrations/versions/     # Alembic Python revisions (0001..0007_smart_calendar_week6)
│   ├── scripts/seed_students.py # Optional dev seeding script
│   ├── app/
│   │   ├── main.py              # FastAPI app factory, middleware, /health, /health/ready, /metrics
│   │   ├── api/v1/              # 13 modular REST/SSE routers
│   │   ├── core/                # config, logging, metrics, rate_limit, security
│   │   ├── data/                # courses_catalog (101 verified URLs), jobs_catalog, skills_catalog
│   │   ├── db/                  # base, models (22 ORM models), session (Neon pooling), sql
│   │   ├── schemas/             # Pydantic request/response models
│   │   └── services/            # 21 domain services (RAG, Groq, timetable, planner, analytics, etc.)
│   └── tests/                   # 88 automated pytest tests (unit, API, E2E, security, AI fallback)
│
├── frontend/
│   ├── Dockerfile               # Node 24 build -> nginx 1.29 runtime
│   ├── vercel.json              # Vercel SPA rewrites + security headers
│   ├── nginx.conf               # Reverse proxy /api & SPA fallback
│   ├── package.json             # React 18, TS, Vite 8, Tailwind, FullCalendar v6, Recharts, Vitest
│   └── src/
│       ├── App.tsx              # Router & providers
│       ├── index.css            # Tailwind theme + FullCalendar light/dark styles
│       ├── components/          # Layout (header, sidebar), NotificationBell, Radix UI primitives
│       ├── config/navigation.ts # Sidebar/header nav registry
│       ├── hooks/               # use-document-title
│       ├── lib/                 # api.ts, auth.ts, auth-storage.ts, career-api.ts, utils.ts
│       ├── pages/               # Landing, Auth (4), Dashboard, Resume, Jobs, Assistant,
│       │                        # Skill Gap, Roadmap, Smart Calendar, Progress, Settings, NotFound
│       ├── providers/           # AuthProvider, ProfileProvider, ThemeProvider
│       ├── types/index.ts       # Shared TS interfaces matching backend schemas
│       └── test/                # 17 Vitest tests (app.test.tsx, week6.test.tsx)
│
└── docs/
    ├── ARCHITECTURE.md / .txt   # Complete system architecture & Mermaid diagrams
    ├── RAG_PIPELINE.md / .txt   # End-to-end RAG implementation & sequence diagram
    ├── USER_WORKFLOW.md / .txt  # User journey flowchart, sequence diagram & feature matrix
    ├── TESTING_RESULTS.md / .txt# Verified test execution matrix
    ├── EVALS.md / .txt          # AI/RAG evaluation methodology & measured metrics
    ├── KNOWN_ISSUES.md          # Open issues, advisories & limitations
    ├── PROJECT_STRUCTURE.md     # This file
    ├── api.md                   # Detailed REST/SSE API reference
    ├── database.md              # Schema, indexes & query reference
    └── deployment.md            # Vercel, Render, Railway & Neon deployment guide
```
