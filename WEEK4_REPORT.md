# Week 4 Report — AI Career Assistant and RAG

**Scope:** Enhanced Groq LLM integration (streaming, structured JSON, rate-limit/timeout resilience, token usage tracking), full Neon PostgreSQL career context, configurable embedding provider & RAG pipeline (`pgvector` + SQLAlchemy JSON fallback), grounded source-cited chatbot, conversation management, anti-fabrication Resume Improvement Assistant, React + TypeScript UI, and automated tests.

**Status:** Implementation complete and verified offline; live Neon `pgvector` extension check, migration execution (`0005_ai_assistant_rag`), and live network calls to Groq / external embedding APIs require a network-enabled environment.

---

## 1. Executive Summary

Week 4 transforms the AI Career Assistant into a **RAG-grounded, conversation-persisted career coach and truthful resume section editor** on top of the existing FastAPI, SQLAlchemy/Neon PostgreSQL, Groq, and React + TypeScript stack — without introducing Supabase, MongoDB, or any additional primary database.

Key highlights:
- **Reused & enhanced Groq service** (`backend/app/services/groq_service.py`) adding configurable per-call model selection, streaming event parsing with `stream_options.include_usage` (plus automatic fallback if a model rejects `stream_options`), token usage tracking persisted on assistant messages and exported via Prometheus/JSON metrics, rate-limit (`429` / `Retry-After`) & timeout handling, and structured JSON schema validation.
- **Separately configurable embedding layer** (`backend/app/services/embedding_service.py`) independent of Groq LLM inference, supporting OpenAI-compatible APIs (`openai`, `ollama`) and a deterministic zero-dependency local dense embedding provider (`LocalHashEmbeddingProvider`) with stemming, career-domain concept expansion, bigrams, character 4-grams, and L2 normalization.
- **Vector store abstraction** (`backend/app/services/vector_store.py`) with `PgVectorStore` (native Neon `pgvector` cosine distance `<=>` queries and HNSW index) and `SqlAlchemyJsonVectorStore` fallback storing vectors in the exact same primary database (`rag_document_chunks.embedding_json`).
- **End-to-end RAG pipeline** (`backend/app/services/rag_service.py`) with overlapping boundary-aware chunking, hash-based incremental per-user indexing across all career records (profile, resume, ATS analysis, skill gaps, roadmap, job recommendations, saved jobs, applications, and ephemeral pasted JDs), top-K semantic retrieval, `[S1]`/`[S2]` source citations, and grounded answer generation.
- **Conversation persistence & strict isolation** (`backend/app/services/conversation_service.py`, `chat_conversations`, `chat_messages`, `rag_document_chunks` in migration `0005_ai_assistant_rag`) with ownership checks (`404` on cross-user access) and cascade deletion.
- **Resume Improvement Assistant** (`backend/app/services/resume_improver_service.py`) supporting `rewrite`, `grammar`, `achievement`, `keywords`, and `project` improvements via Groq structured JSON output (and deterministic guided fallback) with strict anti-fabrication rules distinguishing verified `added_keywords` from unverified `suggested_keywords`.
- **Upgraded React + TypeScript UI** (`frontend/src/pages/assistant-page.tsx`) with Career Chat + Resume Improver tabs, Conversation History sidebar, SSE streaming display with Stop button, collapsible Retrieved Sources citation panel, RAG backend & index sync indicator, saved/matched job selector, token usage badges, and copyable improved resume output.

---

## 2. Deliverables Checklist

| Deliverable | Status | Implementation |
| --- | --- | --- |
| 1. Working career chatbot | Complete | `backend/app/services/assistant_service.py`, `POST /api/v1/assistant/chat`, `POST /api/v1/assistant/chat/stream` |
| 2. Groq integration | Complete | `backend/app/services/groq_service.py` (configurable model, streaming events, structured JSON, timeouts, `429` retry, token usage) |
| 3. RAG pipeline | Complete (offline-tested via `json_sql`; `pgvector` SQL mocked; live Neon check pending network) | `backend/app/services/embedding_service.py`, `backend/app/services/vector_store.py`, `backend/app/services/rag_service.py`, `/api/v1/assistant/rag/*` |
| 4. Neon-backed conversation history | Complete (migration generated; live Neon apply pending network) | `backend/app/db/models.py`, `backend/app/services/conversation_service.py`, `backend/db/migrations/0005_ai_assistant_rag.sql`, `backend/migrations/versions/0005_ai_assistant_rag.py` |
| 5. Resume improvement assistant | Complete | `backend/app/services/resume_improver_service.py`, `POST /api/v1/assistant/resume-improve`, UI Resume Improver tab |
| 6. `WEEK4_REPORT.md` | Complete | This report |

---

## 3. Architecture & Key Changes

### 3.1 Groq LLM Service Enhancements (`backend/app/services/groq_service.py`)
- Preserved backward compatibility for `chat_completion`, `structured_completion`, and `stream_chat_completion`.
- Added `TokenUsage`, `GroqCompletionResult`, `GroqStructuredResult`, and `GroqStreamEvent`.
- Added `chat_completion_with_usage(...)`, `structured_completion_with_usage(...)`, and `stream_chat_completion_events(...)`:
  - Per-call `model` override (defaults to `GROQ_MODEL`).
  - Captures `prompt_tokens`, `completion_tokens`, and `total_tokens` and records counters in `app/core/metrics.py` (`groq_tokens` in JSON snapshot and `groq_tokens_total` in Prometheus exposition).
  - Handles HTTP `429` with `Retry-After` / exponential backoff on both standard and streaming requests, plus typed `GroqRateLimitError`, `GroqTimeoutError`, `GroqAPIError`, `GroqValidationError`, and `GroqNotConfiguredError`.
  - Requests `stream_options: {"include_usage": True}` on streams and transparently retries without it if an upstream model returns HTTP `400`.
- All API keys remain strictly server-side.

### 3.2 RAG Architecture (`embedding_service.py`, `vector_store.py`, `rag_service.py`)
Because Groq provides LLM inference rather than a vector database or embedding service, embeddings and vector storage are independently configurable:
- **Environment settings** (`backend/app/core/config.py`):
  - `EMBEDDING_PROVIDER` (`auto` | `openai` | `ollama` | `local`)
  - `EMBEDDING_API_KEY`, `EMBEDDING_BASE_URL`, `EMBEDDING_MODEL`, `EMBEDDING_DIMENSIONS` (default `256`), `EMBEDDING_TIMEOUT_SECONDS`
  - `VECTOR_STORE_BACKEND` (`auto` | `pgvector` | `json_sql`)
  - `RAG_TOP_K`, `RAG_CHUNK_SIZE`, `RAG_CHUNK_OVERLAP`, `RAG_MIN_SCORE`
- **Document chunking**: boundary-aware overlapping chunker (`chunk_text`) covering profile, parsed resume, ATS analysis, skill gap analysis, learning roadmap stages, job recommendations (`job_match_results`), saved jobs, applications, and ephemeral job descriptions.
- **Incremental indexing**: SHA-256 content hashes avoid re-embedding unchanged documents.
- **Vector store backends**:
  - `PgVectorStore`: auto-detected on PostgreSQL when both the `vector` extension and `rag_document_chunks.embedding` column exist; uses `<=>` cosine distance and `hnsw (embedding vector_cosine_ops)`.
  - `SqlAlchemyJsonVectorStore`: fallback using `embedding_json` (`JSONB` on Neon, `JSON` on SQLite) with strict `user_id` filtering and in-Python cosine similarity.
- **Grounded generation & citations**: retrieved chunks are formatted as `[S1]`, `[S2]`, ... inside the system prompt, returned in `sources` (both JSON and SSE `meta`/`done`), persisted on `chat_messages`, and cited inline in generated answers.

### 3.3 Full Career Context & Chatbot Capabilities (`assistant_service.py`)
`load_assistant_snapshot(...)` loads all user-owned data strictly scoped by `user_id`:
- Profile & technical skills
- Parsed resume & ATS analysis
- Target role & optional selected `job_id` / pasted job description
- Skill gap analysis & readiness score
- Active learning roadmap & stage completion
- Job recommendations (`job_match_results`)
- Saved jobs & application tracker status / interview dates

Both the Groq system prompt and the deterministic guided engine handle:
1. How can I improve my resume?
2. Why is my ATS score low?
3. Which skills am I missing?
4. Which jobs should I apply for?
5. Suggest portfolio projects for my career.
6. Prepare interview questions.
7. Explain technical concepts.
8. Help me plan my study schedule.
9. Compare my resume against a specific job.

### 3.4 Neon Schema & Migration (`0005_ai_assistant_rag`)
Added three SQLAlchemy models (`backend/app/db/models.py`) and migration files (`backend/db/migrations/0005_ai_assistant_rag.sql`, `backend/migrations/versions/0005_ai_assistant_rag.py`):
- `chat_conversations`: owned by `profiles(id)` (`CASCADE`), indexed on `(user_id, last_message_at desc)`.
- `chat_messages`: owned by `chat_conversations(id)` & `profiles(id)` (`CASCADE`), `role` check (`user`, `assistant`), stores `mode`, `model`, `sources` (JSONB), and token usage columns (`prompt_tokens`, `completion_tokens`, `total_tokens`).
- `rag_document_chunks`: owned by `profiles(id)` (`CASCADE`), unique `(user_id, source_type, source_id, chunk_index)`, stores `content`, `content_hash`, `metadata_json`, embedding provider/model/dim metadata, `embedding_json` (JSONB fallback), plus conditional native `embedding vector(256)` + HNSW index when `pgvector` is enabled on Neon.

### 3.5 Resume Improvement Assistant (`resume_improver_service.py`)
- Endpoint: `POST /api/v1/assistant/resume-improve`
- Sections: `summary`, `experience`, `projects`, `skills`, `education`, `other`
- Actions: `rewrite`, `grammar`, `achievement`, `keywords`, `project`
- Uses `GroqService.structured_completion_with_usage(...)` against `GroqResumeImprovePayload` with strict anti-fabrication rules:
  - Never invents experience, employers, dates, degrees, certifications, metrics, or percentages.
  - Uses explicit placeholders (`[add verified scope or outcome if available]`) when metrics are missing.
  - Separates truthful `added_keywords` (supported by resume/profile) from `suggested_keywords` (missing from verified skills).

### 3.6 Frontend (`frontend/src/pages/assistant-page.tsx`, `career-api.ts`, `types/index.ts`)
- **Career Chat tab**: Conversation History sidebar (create, open, delete), streaming SSE replies with Stop button, Markdown rendering (headings, bullets, tables), collapsible **Retrieved sources** citation panel, RAG backend & mode badges, token usage indicator, career context panel (resume selector, saved/matched job selector, custom JD, RAG index sync), and suggested prompts.
- **Resume Improver tab**: section & action selectors, optional target job/JD selector, input editor, copyable improved text, changes made, verified vs. suggested keyword badges, and anti-fabrication warning alert.

---

## 4. Verification Results

All checks below ran after the final code edits:

| Check | Command | Result |
| --- | --- | --- |
| Backend unit & API tests | `backend\.venv\Scripts\python.exe -m pytest -q` | **73 passed** (58 existing + 15 new tests in `tests/test_assistant_rag_week4.py`) |
| Backend linter | `backend\.venv\Scripts\python.exe -m ruff check .` | **All checks passed!** |
| Alembic SQL generation | `backend\.venv\Scripts\alembic.exe upgrade 0004_jobs_matching_tracker:0005_ai_assistant_rag --sql` | **Valid DDL generated** |
| Frontend TypeScript check | `npm run typecheck` | **Passed** |
| Frontend unit/UI tests | `npm run test` | **13 passed** (`src/test/app.test.tsx`, mocked `career-api` and `auth`) |
| Frontend production build | `npm run build` | **Passed** (Vite 8.4.2 / Rolldown, 1.69s) |

### Test Coverage Matrix (Week 4)
- **Groq responses & model config**: verified custom model override, `usage` parsing, and Prometheus/JSON metric counters.
- **Invalid JSON responses**: verified `GroqValidationError` on malformed JSON and Pydantic schema mismatch.
- **Rate limits & timeouts**: verified `429` retry + `Retry-After` + `GroqRateLimitError` and `GroqTimeoutError`.
- **Streaming**: verified SSE `meta`/`delta`/`done` events and streaming token usage capture.
- **RAG retrieval & grounding**: verified overlapping chunking, local dense cosine ranking, OpenAI-compatible embedding client, `PgVectorStore` `<=>` cosine SQL with `user_id` scoping, end-to-end `/rag/reindex` + `/rag/status` + `/rag/search`, and grounded chat responses citing `[S1]`.
- **Missing context**: verified graceful response for users without resume/roadmap/jobs.
- **Unauthorized access**: verified `401` across all new Week 4 endpoints without bearer token.
- **User data isolation**: verified zero cross-user leakage across `/rag/search`, `/assistant/chat`, and conversation CRUD (`404` on foreign `conversation_id`).
- **Conversation history**: verified create, list, auto-append, SSE persistence, rename, and cascading delete.
- **Resume Improvement Assistant**: verified guided typo correction, weak-verb upgrades, anti-fabrication placeholders, verified vs. suggested keywords, and mocked Groq structured JSON output.

---

## 5. Incomplete / Environment-Dependent Items

The sandbox environment has no outbound network access (`socket.gaierror: [Errno 11001] getaddrinfo failed` when probing Neon). Run the following in a network-enabled environment:

1. **Confirm `pgvector` availability & apply migration `0005_ai_assistant_rag` on live Neon PostgreSQL**:
   - Run `cd backend && alembic upgrade head` using `ALEMBIC_DATABASE_URL` / `DATABASE_URL_UNPOOLED`.
   - Call `GET /api/v1/assistant/rag/status` to confirm `pgvector_available: true` and `backend: "pgvector"` (or confirm graceful `json_sql` fallback if the extension is not enabled on the Neon branch).
2. **Live Groq & optional external embedding smoke tests**:
   - Verify live Groq streaming completions, `stream_options.include_usage` responses, and structured JSON outputs for `/assistant/resume-improve` with a real `GROQ_API_KEY`.
   - If using an external embedding model (`EMBEDDING_PROVIDER=openai` or `ollama`), verify dimension alignment (`EMBEDDING_DIMENSIONS=256` to match the `vector(256)` column, or update the migration column width accordingly).
3. **End-to-end browser check**:
   - Verify live SSE streaming, conversation switching/deletion, and RAG citation expansion against the running FastAPI + Neon backend.
