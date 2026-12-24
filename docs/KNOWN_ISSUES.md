# Known Issues & Limitations

| ID | Severity | Area | Description | Recommended Fix |
| --- | --- | --- | --- | --- |
| KI-01 | **High (Security)** | Repository | `student_credentials.txt` is tracked in Git in the repo root. | Remove from Git tracking/history (`git rm --cached` + BFG/filter-repo if public) and rotate demo passwords. |
| KI-02 | Medium | Deployment | Live cloud deployment (Vercel, Render/Railway) has not been executed from this local machine (no CLIs/credentials installed). | Deploy using `docs/deployment.md`, `frontend/vercel.json`, and `render.yaml` / `backend/railway.json`. |
| KI-03 | Medium | RAG Quality | Default `LocalHashEmbeddingProvider` (`hashed-ngram-v1-256`) uses lexical/n-gram feature hashing (`MRR=0.729` on 8-query eval). | Configure `EMBEDDING_PROVIDER=openai` or `ollama` for stronger semantic recall on paraphrased queries. |
| KI-04 | Medium | Rate Limiting | `RateLimitMiddleware` keeps counters in process memory (effective for single-instance deploys). | Switch to Redis-backed rate limiting if scaling to multiple backend replicas. |
| KI-05 | Low | Testing | Real browser responsive visual QA (Playwright) has not been executed yet; 23-case live LLM eval has not been re-run after final-audit fixes. | Run browser QA post-deployment and re-run the 23-case eval suite. |
| KI-06 | Low | Email | Outbound SMTP password-reset and reminder emails require `SMTP_*` env vars. | Configure SMTP provider (e.g., Resend, Brevo, SendGrid) in production. |
| KI-07 | Low | Resume Parser | Uses `pypdf` (not PyMuPDF) and does not OCR scanned/image-only PDFs. | Keep text-based PDF requirement documented, or add optional OCR/PyMuPDF if needed. |
| KI-08 | Low | Deprecations | 2 non-blocking Starlette deprecation warnings appear in pytest (`httpx2` and `HTTP_422_UNPROCESSABLE_ENTITY`). | Replace `HTTP_422_UNPROCESSABLE_ENTITY` with `HTTP_422_UNPROCESSABLE_CONTENT` in a future cleanup. |
| KI-09 | Low | Evaluation | No human-labeled dataset yet for job recommendation relevance (nDCG/P@K) or real-world resume precision. | Curate a 20–50 sample labeled evaluation set. |
| KI-10 | Low | Repo Hygiene | Root contains legacy `RAG_PIPELINE.txt` and `Gemini_Generated_Image_*.png` alongside `docs/` (preserved safely during audit because README may reference image). | Confirm whether root `RAG_PIPELINE.txt` can be removed in favor of `docs/RAG_PIPELINE.txt`. |
