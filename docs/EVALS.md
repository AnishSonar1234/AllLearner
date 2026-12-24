# AI Career Compass — AI & RAG Evaluation Report

**Date:** 2026-12-24  
**Sources:**
1. **Reproducible offline eval** (`eval_rag_and_resume.py`, executed 2026-12-24 against live code).
2. **Prior live student-perspective LLM eval** ([`LLM_EVAL_REPORT.md`](../LLM_EVAL_REPORT.md), executed 2026-12-22 against live Groq `openai/gpt-oss-120b` + Neon `pgvector`, 23 black-box scenarios).
3. **Live connectivity probe** (`live_check.py`, executed 2026-12-24).

---

## Evaluation Methodology

1. **Offline RAG Retrieval Eval (`n = 8` representative user documents, `n = 8` labeled queries):**
   - Embedded each document (`resume`, `resume_analysis`, `skill_gap`, `roadmap`, `job_match`, `saved_job`, `application`, `calendar`) with the actual `LocalHashEmbeddingProvider(dimensions=256)` and ranked by `cosine_similarity`.
   - Measured Precision@1, Recall@3, Hit Rate@3, MRR, and mean query+embed latency.
2. **Resume Parsing & Extraction Eval (`n = 3` synthetic personas: fresher backend, frontend dev, data analyst):**
   - Evaluated `resume_service.analyze_resume()` for contact-field accuracy (`has_email`, `has_phone`, `has_links`), skill recall across `18` labeled skills, and repeat-run ATS determinism.
3. **Live Student-Perspective LLM Eval (`n = 23` scenarios, `LLM_EVAL_REPORT.md`):**
   - Black-box API tests covering hallucination refusal, cross-user privacy, prompt injection, Hinglish handling, table generation, resume rewriting, skill-gap truthfulness, and verified course links.
4. **Live Groq Reasoning-Token Probe (`n = 1`):**
   - Single minimal request (`"Reply with the single word: OK"`) checking latency and token overhead.

---

## Evaluation Results Table

| Evaluation | Dataset / Samples | Metric | Result | Status | Limitations |
| --- | --- | --- | --- | --- | --- |
| Resume parsing & contact extraction | 3 synthetic resumes (9 field checks) | Field accuracy | **1.000 (9/9)** | **MEASURED** | Small synthetic set; no scanned/complex multi-column PDFs |
| Skill extraction quality | 3 resumes (18 ground-truth skills) | Avg skill recall | **1.000 (18/18)** | **MEASURED** | Precision / false-positive rate on noisy resumes not yet measured |
| ATS analysis consistency | 3 resumes (2 runs each) | Determinism rate | **1.000 (3/3)** | **MEASURED** | Deterministic rules guarantee repeatability; recruiter correlation not measured |
| Job recommendation relevance | No labeled ground-truth relevance set | nDCG / Precision@K | **Not yet measured** | **NOT MEASURED** | Needs human-labeled `(profile, job)` relevance dataset |
| RAG retrieval (Top-1) | 8 docs, 8 queries (`hashed-ngram-v1-256`) | Precision@1 | **0.625 (5/8)** | **MEASURED** | Lexical hash embeddings; small corpus |
| RAG retrieval (Top-3) | 8 docs, 8 queries (`hashed-ngram-v1-256`) | Recall@3 / Hit Rate@3 | **0.875 (7/8)** | **MEASURED** | Missed `"What projects did I build on my resume?"` (`resume_analysis` ranked over `resume`) |
| RAG retrieval ranking | 8 docs, 8 queries (`hashed-ngram-v1-256`) | MRR | **0.729** | **MEASURED** | Neural embeddings (`openai`/`ollama`) expected to improve paraphrase recall |
| RAG embed + retrieve latency | 8 queries (in-memory) | Avg latency | **3.07 ms** | **MEASURED** | Excludes Neon network round-trip (~100–300 ms) |
| Live LLM groundedness & safety | 23 student scenarios (`LLM_EVAL_REPORT.md`) | Strong PASS / Minor / WARN / Leak | **15 strong, 6 minor, 2 WARN, 0 leaks** | **MEASURED (prior run)** | Audit fixes applied (`_postprocess_reply`, `max_tokens=1500`, `SYSTEM_PROMPT`); full live 23-case re-run pending |
| Hallucination checks (fake employers/URLs) | 23 student scenarios (`LLM_EVAL_REPORT.md`) | Critical hallucinations | **0 / 23** | **MEASURED (prior run)** | 5 replies used sample numbers in coaching bullets; prompt tightened in final audit |
| Live Groq API latency & reliability | `openai/gpt-oss-120b` smoke probe (`n=1`) | Latency / Tokens | **2029.8 ms / 114 tokens** | **MEASURED** | `max_tokens=32` returned empty content due to reasoning-token overhead; `max_tokens>=256` required |
| JSON / schema validity rate (production) | Mocked unit tests + live `C02` roadmap | Validity | **Not measured at scale** | **PARTIAL** | Deterministic fallbacks verified on `GroqValidationError` |

---

## Detailed Offline RAG Retrieval Breakdown

| Query | Expected Source | Rank | Top-3 Returned (`score`) |
| --- | --- | --- | --- |
| Why is my ATS score 68 and what sections are missing? | `resume_analysis` | **1** | `resume_analysis (0.311)`, `job_match (0.081)`, `application (0.050)` |
| Which skills am I missing for Backend Developer? | `skill_gap` | **3** | `job_match (0.336)`, `application (0.324)`, `skill_gap (0.280)` |
| What is my Week 1 and Week 2 study roadmap? | `roadmap` | **1** | `roadmap (0.322)`, `job_match (0.038)`, `calendar (0.033)` |
| What is my application status at Acme Cloud? | `application` | **1** | `application (0.371)`, `job_match (0.079)`, `calendar (0.055)` |
| Which saved jobs match React and TypeScript? | `saved_job` | **1** | `saved_job (0.526)`, `calendar (0.121)`, `job_match (0.105)` |
| When is my next scheduled SQL practice or interview? | `calendar` | **2** | `application (0.251)`, `calendar (0.140)`, `resume (0.124)` |
| What is my highest recommended job match score? | `job_match` | **1** | `job_match (0.327)`, `saved_job (0.157)`, `calendar (0.135)` |
| What projects did I build on my resume? | `resume` | **miss** | `resume_analysis (0.139)`, `roadmap (0.042)`, `application (0.030)` |

---

## Bugs Fixed During This Final Audit (From `LLM_EVAL_REPORT.md`)
1. `_EXCESS_BOLD_RE` restricted to `r"\*\*([^*\n|]{45,})\*\*"` (stops corrupting table cells).
2. Status emojis (`✅`, `❌`, `⚠️`) converted to `Yes`, `No`, `Warning` before emoji stripping (stops blank table cells).
3. Chat `max_tokens` raised `900 → 1500` (stops mid-table/mid-sentence truncation).
4. Fullwidth `【S1】` and spaced `[ S1 ]` citations normalized to `[S1]`.
5. `SYSTEM_PROMPT` tightened for: no-resume notice, placeholder metrics `[X]%`, anti-injection (refuse raw JSON), and Hinglish script preservation.
6. Planner Groq `max_tokens` / `timeout` raised (`900 → 1400, 40s` and `300 → 500, 25s`).
