# AI Career Compass — Complete RAG Pipeline Documentation

This document describes the **actual implemented RAG pipeline** in [`backend/app/services/rag_service.py`](../backend/app/services/rag_service.py), [`embedding_service.py`](../backend/app/services/embedding_service.py), [`vector_store.py`](../backend/app/services/vector_store.py), and [`assistant_service.py`](../backend/app/services/assistant_service.py).

---

## Stage-by-Stage Implementation Status

| Stage | Status | Module |
| --- | --- | --- |
| 1. Data Ingestion | **IMPLEMENTED** | `rag_service.collect_user_career_documents()` |
| 2. Data Extraction & Validation | **IMPLEMENTED** | `resume_service.extract_text()` |
| 3. Chunking | **IMPLEMENTED** | `rag_service.chunk_text()` |
| 4. Embedding Generation | **IMPLEMENTED** | `embedding_service.py` (`local` default; optional `openai`/`ollama`) |
| 5. Vector Storage | **IMPLEMENTED** | `vector_store.py` (`pgvector` active on Neon + `json_sql` fallback) |
| 6. Retrieval & Threshold Fallback | **IMPLEMENTED** | `rag_service.retrieve_career_context()` (reranking: **NOT IMPLEMENTED**) |
| 7. Context Construction | **IMPLEMENTED** | `rag_service.format_rag_context()`, `assistant_service._format_context_block()` |
| 8. Generation (Groq API) | **IMPLEMENTED** | `groq_service.py`, `assistant_service.py` |
| 9. Response Delivery & Citations | **IMPLEMENTED** | `assistant.py` (REST & SSE), `assistant-page.tsx` |
| 10. Automated Online Evaluation | **PARTIALLY IMPLEMENTED** | Offline eval + live student-perspective eval (`LLM_EVAL_REPORT.md`); continuous automated CI LLM-judge evals: **NOT IMPLEMENTED** |

---

## 1. Data Ingestion

`collect_user_career_documents()` gathers **strictly user-scoped** records (`WHERE user_id = :user_id`) from Neon PostgreSQL:
- **Profile** (`profile`): name, target role, headline, location, bio, canonicalized skills.
- **Latest / selected Resume** (`resume`): extracted resume text.
- **ATS Analysis** (`resume_analysis`): score, grade, summary, present/missing sections, detected skills, strengths, suggestions.
- **Skill Gap Analysis** (`skill_gap`): deterministic role readiness %, matched skills, missing skills with priority.
- **Legacy Learning Roadmap** (`roadmap`): stages, durations, focus skills, completion counts.
- **Job Recommendations / Matches** (`job_match`): top 8 `job_match_results` joined with `jobs`.
- **Saved Jobs** (`saved_job`): up to 10 bookmarked roles and user notes.
- **Applications** (`application`): up to 15 tracked applications, status, dates, notes.
- **Skill Proficiency Assessments** (`skill_assessment`): Week 5 confirmed/unverified proficiency levels *(added in Week 6 integration)*.
- **Active Learning Roadmap** (`learning_roadmap`): Week 5 versioned roadmap modules, priorities, statuses *(added in Week 6 integration)*.
- **Upcoming Calendar Events** (`calendar`): up to 10 incomplete events *(added in Week 6 integration)*.
- **Ephemeral Job Description** (`job_description`): pasted target JD scored in-memory without persisting to the DB.

*Not ingested:* general third-party career coaching PDFs or web-scraped blogs (**NOT IMPLEMENTED**).

---

## 2. Data Extraction

Implemented in `backend/app/services/resume_service.py`:
- **Supported formats:** `.pdf` (`pypdf.PdfReader`), `.docx` (`python-docx`), `.txt` / `.md` (UTF-8 with Latin-1 fallback). *(Note: uses `pypdf`, not PyMuPDF.)*
- **Header validation:** PDF requires `%PDF-` magic bytes; DOCX requires `PK\x03\x04` ZIP header.
- **Cleaning & limits:** Replaces null bytes (`\x00`), collapses whitespace, caps extracted text at `MAX_TEXT_CHARS = 80,000`, rejects empty/image-only documents (< 40 characters) with `422 Unprocessable Content`.
- **Metadata extracted:** filename, content type, size, ATS score, detected skills, word count, section presence, email/phone/links flags.

---

## 3. Chunking

Implemented in `rag_service.chunk_text()`:
- **Strategy:** Paragraph-first (`\n\n`), sentence-splitting fallback (`(?<=[.!?])\s+`), and hard sliding-window slicing for oversized sentences.
- **Defaults (configurable via env):** `RAG_CHUNK_SIZE = 750` chars, `RAG_CHUNK_OVERLAP = 120` chars.
- **Rationale:** Preserves semantic boundaries in resumes and roadmap modules while bounding context size and preventing fact loss across chunk borders.

---

## 4. Embedding Generation

Implemented in `backend/app/services/embedding_service.py` (completely independent of Groq):
- **`LocalHashEmbeddingProvider` (default when no `EMBEDDING_API_KEY` is set):**
  - Model: `hashed-ngram-v1-256` (`256` dimensions).
  - Features: stemmed unigrams (`w:`), raw forms (`r:`), career-domain concept expansions (`c:`), character 4-grams (`g:`), word bigrams (`b:`).
  - Uses signed `blake2b` feature hashing + `1 + log(tf)` weighting + L2 normalization.
  - Zero external API dependency; enables deterministic offline retrieval.
- **`OpenAICompatibleEmbeddingProvider` (optional):** supports `EMBEDDING_PROVIDER=openai` (`text-embedding-3-small`) or `ollama` (`nomic-embed-text`).
- **Failure handling:** On `EmbeddingError`, `_safe_embed()` logs a warning and degrades automatically to `LocalHashEmbeddingProvider`.
- **Incremental indexing:** Computes SHA-256 `content_hash` per `(model_name, chunk_text)` and skips re-embedding when unchanged.

---

## 5. Vector Storage

Implemented in `backend/app/services/vector_store.py`:
- **Table:** `public.rag_document_chunks` (same Neon PostgreSQL database — no external vector DB introduced).
- **Backends (`VECTOR_STORE_BACKEND=auto`):**
  1. **`PgVectorStore` (`pgvector`):** Active on live Neon PostgreSQL (`pg_extension = 'vector'` verified `True`). Uses native `embedding vector(256)` column with cosine distance operator (`<=>`).
  2. **`SqlAlchemyJsonVectorStore` (`json_sql`):** Fallback using `embedding_json` (JSONB/JSON) + Python cosine similarity (used on SQLite tests or Postgres without pgvector).
- **Metadata columns:** `user_id`, `source_type`, `source_id`, `source_label`, `chunk_index`, `content`, `content_hash`, `metadata_json`, `embedding_provider`, `embedding_model`, `embedding_dim`.
- **User isolation:** Every SQL query, upsert, delete, and similarity search strictly filters `WHERE user_id = :user_id`.

---

## 6. Retrieval

- **Method:** Cosine similarity (`1 - (embedding <=> query_vec)` in pgvector, dot product / norms in JSON fallback).
- **Top-K:** `RAG_TOP_K = 6` (configurable).
- **Relevance threshold:** `RAG_MIN_SCORE = 0.05`. If zero chunks meet `min_score` but the user has indexed documents, falls back to top-3 chunks (`min_score = -1.0`) so general questions still receive grounded context.
- **Metadata filtering:** Supports `source_types` filter in `VectorStore.search()`.
- **Cross-encoder / LLM reranking:** **NOT IMPLEMENTED.**

---

## 7. Context Construction

- Retrieved chunks are formatted by `format_rag_context()` with reference tags `[S1]`, `[S2]`, ... including `source_type`, `source_label`, and `relevance`.
- `assistant_service._build_messages()` combines:
  1. `SYSTEM_PROMPT` (strict grounding rules, fresher/senior tailoring, citation rules, no-resume notice, anti-injection, placeholder metrics, script preservation).
  2. Grounded context block (profile, ATS breakdown, skill gaps, roadmap, jobs, saved jobs, applications, retrieved RAG chunks).
  3. Last 10 conversation turns (`request.history[-10:]`).
  4. Current user message.
- **Token budget pruning / dynamic summarization:** **PARTIALLY IMPLEMENTED** (history capped at 10 turns, jobs/apps/events capped by SQL `LIMIT`, no tiktoken exact counting).

---

## 8. Generation

- **Client:** `GroqService` (`backend/app/services/groq_service.py`) calling `https://api.groq.com/openai/v1/chat/completions`.
- **Model:** `openai/gpt-oss-120b` (configurable via `GROQ_MODEL`).
- **Chat parameters:** `temperature=0.25`, `max_tokens=1500` *(raised from `900` during final audit to prevent mid-table/mid-sentence truncation)*, timeout `35s` (REST) / `60s` (SSE stream), retries `2` with exponential backoff on `429`/`5xx`.
- **Post-processing (`_postprocess_reply`):** Converts status emojis (`✅`→`Yes`, `❌`→`No`, `⚠️`→`Warning`) before stripping decorative emojis, normalizes fullwidth `【S1】` / spaced `[ S1 ]` citations → `[S1]`, restricts bold stripping to single-cell/single-line spans (`r"\*\*([^*\n|]{45,})\*\*"`).
- **Fallback:** Missing key, rate limit, timeout, or API error degrades cleanly to `_guided_reply()` (`mode="guided"`).

---

## 9. Response Delivery

- `POST /api/v1/assistant/chat` returns JSON `{reply, mode, model, usage, sources, rag_backend, conversation_id, conversation_title, suggested_prompts, disclaimer}`.
- `POST /api/v1/assistant/chat/stream` streams Server-Sent Events (`meta`, `delta`, `done`).
- Frontend (`assistant-page.tsx`) persists threads, renders Markdown tables/headings, displays `[S1]` citation source cards, token usage, and `ai` / `guided` mode badges.

---

## 10. Sequence Diagram

```mermaid
sequenceDiagram
  participant U as User (Browser)
  participant FE as assistant-page.tsx
  participant API as POST /api/v1/assistant/chat(/stream)
  participant RAG as rag_service.py
  participant EMB as EmbeddingProvider
  participant VS as VectorStore (pgvector / json_sql)
  participant LLM as Groq API (openai/gpt-oss-120b)
  participant DB as Neon PostgreSQL

  U->>FE: Ask career question
  FE->>API: Request + Bearer JWT + conversation_id
  API->>RAG: sync_user_rag_index(user_id)
  RAG->>DB: Load user-scoped docs (profile, resume, gaps, roadmaps, jobs, apps, calendar)
  RAG->>EMB: Embed changed chunks (SHA-256 hash diff)
  EMB-->>RAG: 256-dim L2 vectors
  RAG->>VS: Upsert chunks scoped to user_id
  API->>EMB: Embed user query
  EMB-->>API: Query vector
  API->>VS: Cosine similarity search (TOP_K=6)
  VS-->>API: Top-K chunks ([S1]..[S6])
  API->>LLM: System prompt + RAG context + last 10 turns + query
  alt Groq succeeds
    LLM-->>API: Grounded answer (REST or SSE deltas)
    API->>API: _postprocess_reply (emojis->Yes/No, citations [S1], bold fix)
  else Groq fails / unconfigured
    API->>API: _guided_reply() deterministic fallback
  end
  API->>DB: Persist chat_messages (sources + token usage)
  API-->>FE: Reply + citations + mode + usage
  FE-->>U: Render Markdown + source cards
```

---

## 11. Known Limitations

1. **Lexical/hash embeddings by default:** `hashed-ngram-v1-256` achieves `0.875` Recall@3 / `0.729` MRR on our 8-query eval but can rank closely-worded summaries above primary documents (e.g., `resume_analysis` vs `resume`). Neural embeddings (`openai`/`ollama`) improve semantic recall.
2. **No reranker stage:** Single-pass cosine similarity only.
3. **Reasoning token overhead:** `openai/gpt-oss-120b` uses reasoning tokens internally; very small `max_tokens` (e.g., `32`) return empty content.
4. **No external knowledge base:** RAG indexes only the authenticated user's career data + ephemeral JD text (no curated industry handbook corpus yet).
5. **No continuous online hallucination judge:** Groundedness is audited via offline/manual evals (`docs/EVALS.md`, `LLM_EVAL_REPORT.md`).
