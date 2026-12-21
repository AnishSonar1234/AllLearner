"""Week 4 tests: Groq resilience, RAG retrieval & grounding, conversations, isolation & resume improver."""

from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from pydantic import BaseModel, Field

from app.core.config import Settings
from app.core.metrics import metrics
from app.db.sql import split_sql_statements
from app.schemas.assistant import AssistantChatRequest, AssistantContext
from app.services import assistant_service, resume_improver_service
from app.services.embedding_service import (
    LocalHashEmbeddingProvider,
    OpenAICompatibleEmbeddingProvider,
    cosine_similarity,
    format_pgvector_literal,
)
from app.services.groq_service import (
    GroqRateLimitError,
    GroqService,
    GroqTimeoutError,
    GroqValidationError,
)
from app.services.rag_service import chunk_text
from app.services.vector_store import PgVectorStore
from tests.conftest import register_user


def _auth_headers(client, full_name: str) -> dict[str, str]:
    session = register_user(client, full_name=full_name)
    return {"Authorization": f"Bearer {session['access_token']}"}


class _SamplePayload(BaseModel):
    summary: str = Field(min_length=5)
    score: int = Field(ge=0, le=100)


# ---------------------------------------------------------------------------
# Groq service: model config, usage tracking, streaming, JSON, rate limits
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_groq_usage_tracking_and_custom_model():
    metrics.reset()
    captured: dict = {}

    class FakeResp:
        status_code = 200
        headers: dict = {}
        text = ""

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {
                "model": "llama-3.3-70b-versatile",
                "choices": [{"message": {"content": "Hello from Groq!"}}],
                "usage": {
                    "prompt_tokens": 120,
                    "completion_tokens": 35,
                    "total_tokens": 155,
                },
            }

    class FakeClient:
        def __init__(self, *args, **kwargs) -> None:
            captured["timeout"] = kwargs.get("timeout")

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args) -> None:
            return None

        async def post(self, url, headers=None, json=None):
            captured["url"] = url
            captured["json"] = json
            return FakeResp()

    settings = Settings(groq_api_key="test-key", groq_model="openai/gpt-oss-120b")
    svc = GroqService(settings, client_factory=FakeClient)
    result = await svc.chat_completion_with_usage(
        [{"role": "user", "content": "Hi"}],
        model="llama-3.3-70b-versatile",
        timeout=12.5,
    )

    assert result.content == "Hello from Groq!"
    assert result.model == "llama-3.3-70b-versatile"
    assert result.usage is not None
    assert result.usage.total_tokens == 155
    assert captured["json"]["model"] == "llama-3.3-70b-versatile"
    assert captured["timeout"] == 12.5

    snap = metrics.snapshot()
    assert snap["groq_tokens"]["prompt"] == 120
    assert snap["groq_tokens"]["completion"] == 35
    assert snap["groq_tokens"]["total"] == 155


@pytest.mark.asyncio
async def test_groq_invalid_json_and_schema_mismatch():
    def _make_client(content: str):
        class FakeResp:
            status_code = 200
            headers: dict = {}
            text = ""

            def raise_for_status(self) -> None:
                return None

            def json(self) -> dict:
                return {"choices": [{"message": {"content": content}}]}

        class FakeClient:
            def __init__(self, *args, **kwargs) -> None:
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args) -> None:
                return None

            async def post(self, *args, **kwargs):
                return FakeResp()

        return FakeClient

    settings = Settings(groq_api_key="test-key", groq_max_retries=0)

    bad_json = GroqService(settings, client_factory=_make_client("not valid json {"))
    with pytest.raises(GroqValidationError, match="valid JSON"):
        await bad_json.structured_completion_with_usage(
            [{"role": "user", "content": "test"}], _SamplePayload
        )

    bad_schema = GroqService(
        settings, client_factory=_make_client(json.dumps({"summary": "ok", "score": 999}))
    )
    with pytest.raises(GroqValidationError, match="schema validation"):
        await bad_schema.structured_completion_with_usage(
            [{"role": "user", "content": "test"}], _SamplePayload
        )


@pytest.mark.asyncio
async def test_groq_rate_limit_and_timeout(monkeypatch):
    async def _no_sleep(_delay: float) -> None:
        return None

    monkeypatch.setattr("app.services.groq_service.asyncio.sleep", _no_sleep)
    attempts = {"count": 0}

    class RateLimitedClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args) -> None:
            return None

        async def post(self, *args, **kwargs):
            attempts["count"] += 1
            return httpx.Response(429, headers={"Retry-After": "0.1"})

    settings = Settings(groq_api_key="test-key", groq_max_retries=1)
    svc = GroqService(settings, client_factory=RateLimitedClient)
    with pytest.raises(GroqRateLimitError):
        await svc.chat_completion([{"role": "user", "content": "hi"}])
    assert attempts["count"] == 2

    class TimeoutClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args) -> None:
            return None

        async def post(self, *args, **kwargs):
            raise httpx.ReadTimeout("timed out")

    svc_timeout = GroqService(
        Settings(groq_api_key="test-key", groq_max_retries=0),
        client_factory=TimeoutClient,
    )
    with pytest.raises(GroqTimeoutError):
        await svc_timeout.chat_completion([{"role": "user", "content": "hi"}])


@pytest.mark.asyncio
async def test_groq_streaming_events_capture_usage():
    lines = [
        'data: {"model":"llama-3.3-70b-versatile","choices":[{"delta":{"content":"Focus on "}}]}',
        'data: {"model":"llama-3.3-70b-versatile","choices":[{"delta":{"content":"FastAPI."}}]}',
        'data: {"model":"llama-3.3-70b-versatile","choices":[],"usage":{"prompt_tokens":50,"completion_tokens":8,"total_tokens":58}}',
        "data: [DONE]",
    ]

    class FakeStreamResponse:
        status_code = 200
        headers: dict = {}

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args) -> None:
            return None

        def raise_for_status(self) -> None:
            return None

        async def aiter_lines(self):
            for line in lines:
                yield line

    class FakeStreamClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args) -> None:
            return None

        def stream(self, *args, **kwargs):
            return FakeStreamResponse()

    svc = GroqService(
        Settings(groq_api_key="test-key", groq_max_retries=0),
        client_factory=FakeStreamClient,
    )
    events = [ev async for ev in svc.stream_chat_completion_events([{"role": "user", "content": "hi"}])]
    deltas = "".join(ev.delta for ev in events if ev.delta)
    done_ev = [ev for ev in events if ev.done][-1]

    assert deltas == "Focus on FastAPI."
    assert done_ev.model == "llama-3.3-70b-versatile"
    assert done_ev.usage is not None
    assert done_ev.usage.total_tokens == 58


# ---------------------------------------------------------------------------
# Chunking, embeddings & vector store abstraction
# ---------------------------------------------------------------------------


def test_chunking_respects_size_and_overlap():
    paragraph = "Python FastAPI PostgreSQL backend engineering with automated testing. " * 25
    chunks = chunk_text(paragraph, chunk_size=260, chunk_overlap=50)
    assert len(chunks) > 2
    assert all(len(c) <= 320 for c in chunks)


@pytest.mark.asyncio
async def test_local_embeddings_rank_relevant_chunk_first():
    provider = LocalHashEmbeddingProvider(dimensions=256)
    docs = [
        "Resume analysis ATS score 62 out of 100 missing sections and weak keywords.",
        "Learning roadmap week 1 learn Docker containers and CI/CD pipelines.",
        "Application for Senior Backend Engineer at Acme status interviewing scheduled.",
    ]
    doc_vecs = await provider.embed_texts(docs)
    q_vec = await provider.embed_query("Why is my ATS score low?")
    scores = [cosine_similarity(q_vec, dv) for dv in doc_vecs]
    assert scores[0] == max(scores)
    assert len(q_vec) == 256


@pytest.mark.asyncio
async def test_openai_compatible_embedding_provider_mock():
    class FakeResp:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {
                "data": [
                    {"index": 1, "embedding": [0.0, 1.0, 0.0, 0.0]},
                    {"index": 0, "embedding": [1.0, 0.0, 0.0, 0.0]},
                ]
            }

    class FakeClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args) -> None:
            return None

        async def post(self, *args, **kwargs):
            return FakeResp()

    provider = OpenAICompatibleEmbeddingProvider(
        provider_name="openai",
        base_url="https://api.openai.com/v1",
        model="text-embedding-3-small",
        api_key="sk-test",
        dimensions=4,
        client_factory=FakeClient,
    )
    vecs = await provider.embed_texts(["first", "second"])
    assert len(vecs) == 2
    assert vecs[0] == [1.0, 0.0, 0.0, 0.0]
    assert vecs[1] == [0.0, 1.0, 0.0, 0.0]


@pytest.mark.asyncio
async def test_pgvector_store_generates_cosine_distance_query():
    captured: dict = {}

    class FakeMappings:
        def all(self):
            return [
                {
                    "id": str(uuid4()),
                    "source_type": "resume_analysis",
                    "source_id": "res-1",
                    "source_label": "ATS Analysis: test.pdf (74/100)",
                    "chunk_index": 0,
                    "content": "Resume scored 74/100.",
                    "metadata_json": {"ats_score": 74},
                    "score": 0.87,
                }
            ]

    class FakeResult:
        def mappings(self):
            return FakeMappings()

    class FakeSession:
        async def execute(self, statement, params=None):
            captured["sql"] = str(statement)
            captured["params"] = params
            return FakeResult()

    store = PgVectorStore(FakeSession(), column_dim=256)
    uid = uuid4()
    query_vec = [0.0] * 256
    query_vec[0] = 1.0
    hits = await store.search(uid, query_vec, top_k=4, min_score=0.1)

    assert "<=>" in captured["sql"]
    assert "user_id = :user_id" in captured["sql"]
    assert captured["params"]["user_id"] == uid
    assert captured["params"]["vec"] == format_pgvector_literal(query_vec)
    assert len(hits) == 1
    assert hits[0].score == 0.87


def test_week4_sql_migration_splits_cleanly():
    sql_path = (
        Path(__file__).resolve().parents[1]
        / "db"
        / "migrations"
        / "0005_ai_assistant_rag.sql"
    )
    statements = split_sql_statements(sql_path.read_text(encoding="utf-8"))
    assert len(statements) >= 12
    assert any("create extension if not exists vector" in s.lower() for s in statements)
    assert any("create table if not exists public.chat_conversations" in s.lower() for s in statements)
    assert any("create table if not exists public.chat_messages" in s.lower() for s in statements)
    assert any("create table if not exists public.rag_document_chunks" in s.lower() for s in statements)


# ---------------------------------------------------------------------------
# API endpoints: auth, RAG retrieval, grounded generation, conversations, isolation
# ---------------------------------------------------------------------------


def test_week4_endpoints_require_authentication(client):
    assert client.get("/api/v1/assistant/conversations").status_code == 401
    assert client.post("/api/v1/assistant/conversations", json={"title": "Test"}).status_code == 401
    assert client.get("/api/v1/assistant/rag/status").status_code == 401
    assert client.post("/api/v1/assistant/rag/reindex").status_code == 401
    assert client.post("/api/v1/assistant/rag/search", json={"query": "skills"}).status_code == 401
    assert client.get("/api/v1/assistant/context-jobs").status_code == 401
    assert (
        client.post(
            "/api/v1/assistant/resume-improve",
            json={"section_type": "experience", "action": "rewrite", "content": "Built backend APIs in Python."},
        ).status_code
        == 401
    )


def test_rag_indexing_search_grounded_chat_and_isolation(client):
    headers_a = _auth_headers(client, "Alice RAG")
    headers_b = _auth_headers(client, "Bob Isolated")

    client.patch(
        "/api/v1/profiles/me",
        headers=headers_a,
        json={"target_role": "Backend Developer", "skills": ["Python", "FastAPI"]},
    )
    resume_a = (
        b"Alice Mercer\nEmail: alice@example.com\n"
        b"Projects:\n- Built GraphQL & FastAPI payment gateway using Python and Redis.\n"
        b"Skills: Python, FastAPI, Redis\n"
    )
    res_up = client.post(
        "/api/v1/resumes/analyze",
        headers=headers_a,
        files={"file": ("alice_resume.txt", resume_a, "text/plain")},
    )
    assert res_up.status_code == 200

    # Generate roadmap for Alice so roadmap chunks are indexed too.
    rm_res = client.post(
        "/api/v1/roadmaps/generate",
        headers=headers_a,
        json={
            "target_role": "Backend Developer",
            "current_skills": ["Python", "FastAPI"],
            "hours_per_week": 8,
        },
    )
    assert rm_res.status_code == 200

    # Reindex & inspect status
    reindex = client.post("/api/v1/assistant/rag/reindex", headers=headers_a)
    assert reindex.status_code == 200
    assert reindex.json()["indexed_chunks"] >= 3
    assert reindex.json()["backend"] == "json_sql"

    status_a = client.get("/api/v1/assistant/rag/status", headers=headers_a)
    assert status_a.status_code == 200
    assert status_a.json()["indexed_chunks"] >= 3

    # Semantic search returns grounded chunks for Alice
    search_a = client.post(
        "/api/v1/assistant/rag/search",
        headers=headers_a,
        json={"query": "payment gateway resume ATS score", "top_k": 4},
    )
    assert search_a.status_code == 200
    sources_a = search_a.json()["sources"]
    assert len(sources_a) >= 1
    assert any(s["source_type"] in {"resume", "resume_analysis"} for s in sources_a)

    # Chat uses RAG and cites retrieved sources
    chat_a = client.post(
        "/api/v1/assistant/chat",
        headers=headers_a,
        json={"message": "Why is my ATS score low and how can I improve my resume?"},
    )
    assert chat_a.status_code == 200
    body_a = chat_a.json()
    assert len(body_a["sources"]) >= 1
    assert body_a["conversation_id"] is not None
    assert "[S1]" in body_a["reply"]
    assert body_a["rag_backend"] == "json_sql"

    # Bob has NO career context -> must receive zero Alice data
    search_b = client.post(
        "/api/v1/assistant/rag/search",
        headers=headers_b,
        json={"query": "payment gateway FastAPI Redis", "top_k": 5},
    )
    assert search_b.status_code == 200
    blob_b = json.dumps(search_b.json()["sources"]).lower()
    assert "alice" not in blob_b
    assert "payment gateway" not in blob_b

    # Missing context still produces a graceful response
    chat_b = client.post(
        "/api/v1/assistant/chat",
        headers=headers_b,
        json={"message": "How can I improve my resume?"},
    )
    assert chat_b.status_code == 200
    assert "no parsed resume" in chat_b.json()["reply"].lower() or "no ats score" in chat_b.json()["reply"].lower()


def test_conversation_crud_history_streaming_and_ownership(client):
    headers_a = _auth_headers(client, "Conv Owner")
    headers_b = _auth_headers(client, "Conv Intruder")

    created = client.post(
        "/api/v1/assistant/conversations",
        headers=headers_a,
        json={"title": "Interview Prep"},
    )
    assert created.status_code == 201
    conv_id = created.json()["id"]

    # Turn 1 via standard chat
    turn1 = client.post(
        "/api/v1/assistant/chat",
        headers=headers_a,
        json={
            "conversation_id": conv_id,
            "message": "Prepare interview questions for Backend Developer",
        },
    )
    assert turn1.status_code == 200
    assert turn1.json()["conversation_id"] == conv_id

    # Turn 2 via SSE stream
    with client.stream(
        "POST",
        "/api/v1/assistant/chat/stream",
        headers=headers_a,
        json={
            "conversation_id": conv_id,
            "message": "Explain RAG concepts simply",
        },
    ) as stream_res:
        assert stream_res.status_code == 200
        raw_sse = stream_res.read().decode("utf-8")
    assert "event: meta" in raw_sse
    assert "event: delta" in raw_sse
    assert "event: done" in raw_sse
    assert "Retrieval-Augmented Generation" in raw_sse

    # Verify persisted history has 4 messages (2 user + 2 assistant)
    detail = client.get(f"/api/v1/assistant/conversations/{conv_id}", headers=headers_a)
    assert detail.status_code == 200
    assert len(detail.json()["messages"]) == 4

    # Rename
    renamed = client.patch(
        f"/api/v1/assistant/conversations/{conv_id}",
        headers=headers_a,
        json={"title": "Backend & RAG Prep"},
    )
    assert renamed.status_code == 200
    assert renamed.json()["title"] == "Backend & RAG Prep"

    # Cross-user ownership enforcement
    assert client.get(f"/api/v1/assistant/conversations/{conv_id}", headers=headers_b).status_code == 404
    assert (
        client.patch(
            f"/api/v1/assistant/conversations/{conv_id}",
            headers=headers_b,
            json={"title": "Hijacked"},
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/api/v1/assistant/chat",
            headers=headers_b,
            json={"conversation_id": conv_id, "message": "Leak it"},
        ).status_code
        == 404
    )
    assert client.delete(f"/api/v1/assistant/conversations/{conv_id}", headers=headers_b).status_code == 404

    # Owner delete cascades cleanly
    deleted = client.delete(f"/api/v1/assistant/conversations/{conv_id}", headers=headers_a)
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/assistant/conversations/{conv_id}", headers=headers_a).status_code == 404


def test_resume_improvement_guided_anti_fabrication(client):
    headers = _auth_headers(client, "Resume Editor User")
    client.patch(
        "/api/v1/profiles/me",
        headers=headers,
        json={"target_role": "Backend Developer", "skills": ["Python", "FastAPI", "Docker"]},
    )

    res = client.post(
        "/api/v1/assistant/resume-improve",
        headers=headers,
        json={
            "section_type": "experience",
            "action": "achievement",
            "content": "responsible for building backend apis in phyton and teh fastapi enviroment",
            "job_description": "Seeking Backend Developer with Python, FastAPI, Docker, Kubernetes, and Terraform.",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["mode"] == "guided"
    # Typos corrected, weak prefix upgraded, placeholder used instead of fabricated numbers
    assert "Delivered" in data["improved_text"]
    assert "Python" in data["improved_text"]
    assert "the" in data["improved_text"]
    assert "[add verified scope or outcome if available]" in data["improved_text"]
    # Docker is verified on profile -> added_keywords; Kubernetes/Terraform are NOT -> suggested_keywords
    assert "Docker" in data["added_keywords"]
    assert "Kubernetes" in data["suggested_keywords"]
    assert "Docker" not in data["suggested_keywords"]


@pytest.mark.asyncio
async def test_resume_improvement_groq_structured_json(monkeypatch):
    class FakeResp:
        status_code = 200
        headers: dict = {}
        text = ""

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {
                "model": "openai/gpt-oss-120b",
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "improved_text": "- Developed REST APIs using FastAPI and PostgreSQL.",
                                    "changes_made": ["Replaced passive wording with action verb."],
                                    "added_keywords": ["PostgreSQL"],
                                    "suggested_keywords": ["Kubernetes"],
                                    "warnings": ["No metrics were invented."],
                                }
                            )
                        }
                    }
                ],
                "usage": {"prompt_tokens": 90, "completion_tokens": 45, "total_tokens": 135},
            }

    class FakeClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args) -> None:
            return None

        async def post(self, *args, **kwargs):
            return FakeResp()

    monkeypatch.setattr(resume_improver_service.httpx, "AsyncClient", FakeClient)

    from app.schemas.assistant import ResumeImproveRequest

    res = await resume_improver_service.improve_resume_section(
        ResumeImproveRequest(
            section_type="projects",
            action="project",
            content="worked on rest apis with fastapi and postgresql",
            job_description="Required: FastAPI, PostgreSQL, Kubernetes.",
        ),
        Settings(groq_api_key="test-key"),
    )
    assert res.mode == "ai"
    assert res.usage is not None
    assert res.usage.total_tokens == 135
    assert "Kubernetes" in res.suggested_keywords


@pytest.mark.asyncio
async def test_assistant_handles_all_core_career_capabilities():
    ctx = AssistantContext(
        target_role="Backend Developer",
        skills=["Python", "FastAPI"],
        resume_text="Dev\ndev@example.com\nProjects:\n- Built FastAPI service with Python.\nSkills: Python, FastAPI\n",
    )
    prompts = [
        ("How can I improve my resume?", "ats"),
        ("Why is my ATS score low?", "ats score"),
        ("Which skills am I missing?", "skill"),
        ("Which jobs should I apply for?", "job"),
        ("Suggest portfolio projects for my career", "project"),
        ("Prepare interview questions", "interview"),
        ("Explain Docker concepts", "docker"),
        ("Help me plan a study schedule", "week 1"),
        ("Compare my resume against a specific job description", "missing"),
    ]
    settings = Settings(groq_api_key="")
    for msg, expected_fragment in prompts:
        req = AssistantChatRequest(message=msg, context=ctx, use_rag=False)
        res = await assistant_service.get_assistant_reply(req, settings)
        assert expected_fragment in res["reply"].lower(), f"Failed for prompt: {msg}"
