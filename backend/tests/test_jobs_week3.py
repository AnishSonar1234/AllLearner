"""Week 3 tests: job search, hybrid matching, Groq service, providers, saved jobs & applications."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import httpx
import pytest
from pydantic import BaseModel

from app.core.config import Settings
from app.services import job_providers
from app.services.groq_service import (
    GroqNotConfiguredError,
    GroqRateLimitError,
    GroqService,
    GroqTimeoutError,
    GroqValidationError,
)
from app.services.job_matching_service import CandidateContext, score_job_hybrid
from tests.conftest import register_user


def _auth_for_new_user(client, full_name: str = "User One") -> dict[str, str]:
    session = register_user(client, full_name=full_name)
    return {"Authorization": f"Bearer {session['access_token']}"}


def test_job_search_filters_sorting_and_pagination(client):
    headers = _auth_for_new_user(client, "Search User")

    # Filter by work_mode=hybrid
    hybrid = client.get(
        "/api/v1/jobs/recommendations",
        headers=headers,
        params={"work_mode": "hybrid", "skills": "Python,PostgreSQL"},
    )
    assert hybrid.status_code == 200
    body = hybrid.json()
    assert body["total"] >= 2
    assert all(job["work_mode"] == "hybrid" for job in body["jobs"])

    # Filter by company and location
    cobalt = client.get(
        "/api/v1/jobs",
        headers=headers,
        params={"company": "Cobalt", "location": "Berlin"},
    )
    assert cobalt.status_code == 200
    assert cobalt.json()["total"] == 1
    assert cobalt.json()["jobs"][0]["company"] == "Cobalt Systems"

    # Filter by role + skill_filter
    by_role = client.get(
        "/api/v1/jobs",
        headers=headers,
        params={"role": "Backend", "skill_filter": "FastAPI"},
    )
    assert by_role.status_code == 200
    assert by_role.json()["total"] >= 1
    assert all(
        "FastAPI" in (job["required_skills"] + job["preferred_skills"])
        for job in by_role.json()["jobs"]
    )

    # Pagination & sorting by company asc
    page1 = client.get(
        "/api/v1/jobs",
        headers=headers,
        params={"sort_by": "company", "sort_order": "asc", "page": 1, "page_size": 5},
    )
    page2 = client.get(
        "/api/v1/jobs",
        headers=headers,
        params={"sort_by": "company", "sort_order": "asc", "page": 2, "page_size": 5},
    )
    assert page1.status_code == 200 and page2.status_code == 200
    p1 = page1.json()
    p2 = page2.json()
    assert p1["page"] == 1
    assert p1["page_size"] == 5
    assert p1["total_pages"] >= 3
    assert len(p1["jobs"]) == 5
    assert p1["jobs"][0]["id"] != p2["jobs"][0]["id"]
    companies = [j["company"].lower() for j in p1["jobs"]]
    assert companies == sorted(companies)


def test_hybrid_matching_uses_resume_and_profile_deterministically(client):
    headers = _auth_for_new_user(client, "Hybrid Matcher")

    # Update profile with target role & partial skills
    client.patch(
        "/api/v1/profiles/me",
        headers=headers,
        json={
            "target_role": "Backend Engineer",
            "headline": "Python Backend Developer with 3 years experience",
            "bio": "Built FastAPI and PostgreSQL APIs. Bachelor of Science in Computer Science.",
            "skills": ["Python", "Git"],
        },
    )

    # Upload resume containing additional skills (FastAPI, PostgreSQL, REST APIs)
    resume_text = (
        b"Ada Developer\n"
        b"Email: ada@example.com | Phone: +1 555 234 5678 | https://github.com/ada\n"
        b"Summary: Backend Engineer with 3+ years of experience building scalable REST APIs.\n"
        b"Experience:\n"
        b"- Built FastAPI microservices and PostgreSQL databases with Docker and CI/CD (2022 - 2025).\n"
        b"Education:\n"
        b"Bachelor of Science in Computer Science, State University.\n"
        b"Skills: Python, FastAPI, PostgreSQL, REST APIs, Docker, Git\n"
    )
    upload = client.post(
        "/api/v1/resumes/analyze",
        headers=headers,
        files={"file": ("resume.txt", resume_text, "text/plain")},
    )
    assert upload.status_code == 200

    recs = client.get("/api/v1/jobs/recommendations", headers=headers)
    assert recs.status_code == 200
    data = recs.json()
    assert "FastAPI" in data["profile_skills"]
    assert "PostgreSQL" in data["profile_skills"]

    top_job = data["jobs"][0]
    assert "Backend" in top_job["title"]
    assert top_job["match_score"] >= 70
    assert top_job["score_breakdown"]["skill_score"] > 0
    assert top_job["score_breakdown"]["semantic_score"] > 0
    assert top_job["experience_compatibility"]
    assert top_job["recommendation_explanation"]

    # Unit check on deterministic scoring bounds
    candidate = CandidateContext(
        skills=["Python", "FastAPI", "PostgreSQL", "REST APIs", "Git"],
        target_role="Backend Engineer",
        experience_years=3.0,
        experience_level="mid",
        education_level="bachelor",
    )
    strong = score_job_hybrid(
        candidate,
        {
            "title": "Backend Engineer (Python)",
            "level": "mid",
            "min_experience_years": 2,
            "max_experience_years": 5,
            "education_requirement": "Bachelor's degree",
            "required_skills": ["Python", "FastAPI", "PostgreSQL", "REST APIs", "Git"],
            "preferred_skills": ["Docker"],
            "description": "Design FastAPI services and PostgreSQL schemas.",
            "responsibilities": ["Build FastAPI APIs"],
        },
    )
    weak = score_job_hybrid(
        candidate,
        {
            "title": "Product Designer",
            "level": "senior",
            "min_experience_years": 6,
            "education_requirement": "Master's degree in Design",
            "required_skills": ["Figma", "UX Design", "Prototyping"],
            "preferred_skills": ["Design Systems"],
            "description": "Lead design systems in Figma.",
            "responsibilities": ["Run usability testing"],
        },
    )
    assert strong["match_score"] > weak["match_score"] + 30


@pytest.mark.asyncio
async def test_groq_service_structured_json_retries_and_errors():
    class SampleSchema(BaseModel):
        summary: str
        score_hint: int

    # Missing key raises GroqNotConfiguredError
    unconfigured = GroqService(Settings(groq_api_key=""))
    with pytest.raises(GroqNotConfiguredError):
        await unconfigured.structured_completion(
            [{"role": "user", "content": "hi"}], SampleSchema
        )

    # Rate-limit 429 then success on retry
    attempts = {"count": 0}

    class RetryResponse:
        def __init__(self, status_code: int, payload: dict | None = None, headers: dict | None = None):
            self.status_code = status_code
            self._payload = payload or {}
            self.headers = headers or {}
            self.text = json.dumps(self._payload)

        def raise_for_status(self) -> None:
            if self.status_code >= 400:
                req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
                raise httpx.HTTPStatusError("err", request=req, response=self)

        def json(self) -> dict:
            return self._payload

    class RetryClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def post(self, *args, **kwargs):
            attempts["count"] += 1
            if attempts["count"] == 1:
                return RetryResponse(429, headers={"retry-after": "0.01"})
            return RetryResponse(
                200,
                {
                    "choices": [
                        {
                            "message": {
                                "content": '```json\n{"summary": "Strong backend fit.", "score_hint": 88}\n```'
                            }
                        }
                    ]
                },
            )

    service = GroqService(
        Settings(groq_api_key="secret-test-key", groq_max_retries=2),
        client_factory=RetryClient,
    )
    parsed = await service.structured_completion(
        [{"role": "user", "content": "analyze"}], SampleSchema
    )
    assert attempts["count"] == 2
    assert parsed.summary == "Strong backend fit."
    assert parsed.score_hint == 88

    # Persistent 429 raises GroqRateLimitError
    class Always429Client(RetryClient):
        async def post(self, *args, **kwargs):
            return RetryResponse(429, headers={"retry-after": "0.01"})

    rate_limited = GroqService(
        Settings(groq_api_key="k", groq_max_retries=1),
        client_factory=Always429Client,
    )
    with pytest.raises(GroqRateLimitError):
        await rate_limited.chat_completion([{"role": "user", "content": "hi"}])

    # Timeout raises GroqTimeoutError
    class TimeoutClient(RetryClient):
        async def post(self, *args, **kwargs):
            raise httpx.ReadTimeout("timed out")

    timed_out = GroqService(
        Settings(groq_api_key="k", groq_max_retries=0),
        client_factory=TimeoutClient,
    )
    with pytest.raises(GroqTimeoutError):
        await timed_out.chat_completion([{"role": "user", "content": "hi"}])

    # Invalid JSON/schema raises GroqValidationError
    class BadJsonClient(RetryClient):
        async def post(self, *args, **kwargs):
            return RetryResponse(200, {"choices": [{"message": {"content": '{"wrong_field": 1}'}}]})

    bad_schema = GroqService(
        Settings(groq_api_key="k", groq_max_retries=0),
        client_factory=BadJsonClient,
    )
    with pytest.raises(GroqValidationError):
        await bad_schema.structured_completion([{"role": "user", "content": "hi"}], SampleSchema)


def test_job_analyze_match_endpoint_uses_groq_and_falls_back(client, monkeypatch):
    headers = _auth_for_new_user(client, "Groq Job Analyzer")

    # Without GROQ_API_KEY, falls back cleanly to hybrid deterministic explanation
    res = client.post("/api/v1/jobs/role-002/analyze-match", headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert body["id"]
    assert body["ai_enhanced"] is False
    assert body["recommendation_explanation"]
    assert body["ai_analysis"]["mode"] == "hybrid_deterministic"

    # With GROQ_API_KEY configured & mocked Groq response
    from app.api.v1 import jobs as jobs_api
    from app.services import groq_service

    monkeypatch.setattr(
        jobs_api,
        "get_settings",
        lambda: Settings(groq_api_key="mock-groq-key", groq_model="llama-3.3-70b-versatile"),
    )

    class FakeGroqResponse:
        status_code = 200
        headers: dict = {}
        text = ""

        def raise_for_status(self):
            return None

        def json(self):
            return {
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "recommendation_explanation": "Groq contextual analysis: strong Python and FastAPI alignment for Cobalt Systems.",
                                    "strengths": ["Python & FastAPI match core requirements"],
                                    "gaps_to_address": ["Gain production Redis experience"],
                                    "tailoring_tips": ["Highlight FastAPI performance metrics"],
                                    "interview_focus": ["PostgreSQL indexing strategies"],
                                }
                            )
                        }
                    }
                ]
            }

    class FakeGroqClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def post(self, *args, **kwargs):
            return FakeGroqResponse()

    monkeypatch.setattr(groq_service.httpx, "AsyncClient", FakeGroqClient)
    # Trigger fresh Groq analysis
    res_ai = client.post(
        "/api/v1/jobs/role-002/analyze-match",
        headers=headers,
        json={"refresh_ai": True},
    )
    assert res_ai.status_code == 200
    ai_body = res_ai.json()
    assert ai_body["ai_enhanced"] is True
    assert "Groq contextual analysis" in ai_body["recommendation_explanation"]
    assert ai_body["ai_analysis"]["mode"] == "groq_ai"


def test_sync_deduplication_and_provider_failure_resilience(client, monkeypatch):
    headers = _auth_for_new_user(client, "Sync User")

    class FakeProviderResponse:
        def __init__(self, payload: dict):
            self._payload = payload

        def raise_for_status(self):
            return None

        def json(self):
            return self._payload

    class FakeSyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def get(self, url, **kwargs):
            if "remotive" in url:
                return FakeProviderResponse(
                    {
                        "jobs": [
                            {
                                "id": 777,
                                "title": "Platform Engineer",
                                "company_name": "CloudNine",
                                "candidate_required_location": "Remote",
                                "description": "<p>Kubernetes, Docker, AWS and Python.</p>",
                                "url": "https://example.com/jobs/777",
                                "publication_date": datetime.now(UTC).isoformat(),
                            },
                            # Duplicate inside same payload
                            {
                                "id": 777,
                                "title": "Platform Engineer",
                                "company_name": "CloudNine",
                                "candidate_required_location": "Remote",
                                "description": "<p>Kubernetes, Docker, AWS and Python.</p>",
                                "url": "https://example.com/jobs/777",
                            },
                        ]
                    }
                )
            raise RuntimeError("Arbeitnow feed offline")

    monkeypatch.setattr(job_providers.httpx, "AsyncClient", FakeSyncClient)
    from app.services import job_service
    job_service.clear_live_jobs_cache()

    first = client.post(
        "/api/v1/jobs/sync",
        headers=headers,
        json={"sources": ["curated", "live", "arbeitnow"], "limit_per_provider": 20},
    )
    assert first.status_code == 200
    body1 = first.json()
    assert "unavailable" in body1["providers"]["arbeitnow"]
    assert body1["providers"]["live"] == "ok (1)"

    # Second sync with same external_id updates in place instead of creating duplicates
    second = client.post(
        "/api/v1/jobs/sync",
        headers=headers,
        json={"sources": ["live"], "limit_per_provider": 20},
    )
    assert second.status_code == 200
    body2 = second.json()
    assert body2["inserted"] == 0
    assert body2["updated"] == 1

    listed = client.get(
        "/api/v1/jobs",
        headers=headers,
        params={"source": "all", "company": "CloudNine"},
    )
    assert listed.status_code == 200
    assert listed.json()["total"] == 1


def test_saved_jobs_applications_and_user_isolation(client):
    headers_a = _auth_for_new_user(client, "User A")
    headers_b = _auth_for_new_user(client, "User B")

    # User A saves a job
    saved = client.post(
        "/api/v1/jobs/role-001/save",
        headers=headers_a,
        json={"notes": "Great entry-level React team"},
    )
    assert saved.status_code == 201
    assert saved.json()["job"]["title"] == "Junior Frontend Engineer"

    # Saving again is idempotent (no duplicate)
    saved_again = client.post("/api/v1/jobs/role-001/save", headers=headers_a)
    assert saved_again.status_code == 201

    list_a = client.get("/api/v1/jobs/saved", headers=headers_a)
    assert list_a.status_code == 200
    assert list_a.json()["total"] == 1

    # User B sees zero saved jobs
    list_b = client.get("/api/v1/jobs/saved", headers=headers_b)
    assert list_b.status_code == 200
    assert list_b.json()["total"] == 0

    # User A creates an application & progresses status -> interviewing -> selected
    created_app = client.post(
        "/api/v1/applications",
        headers=headers_a,
        json={
            "job_id": "role-001",
            "status": "applied",
            "notes": "Submitted tailored React portfolio",
        },
    )
    assert created_app.status_code == 201
    app_id = created_app.json()["id"]
    assert created_app.json()["status"] == "applied"
    assert created_app.json()["applied_at"] is not None

    interviewing = client.patch(
        f"/api/v1/applications/{app_id}",
        headers=headers_a,
        json={
            "status": "interviewing",
            "interview_date": "2026-12-20T14:00:00Z",
            "notes": "Technical screen scheduled with hiring manager",
        },
    )
    assert interviewing.status_code == 200
    assert interviewing.json()["status"] == "interviewing"
    assert interviewing.json()["interview_date"] is not None

    selected = client.patch(
        f"/api/v1/applications/{app_id}",
        headers=headers_a,
        json={"status": "selected"},
    )
    assert selected.status_code == 200
    assert selected.json()["status"] == "selected"

    apps_a = client.get("/api/v1/applications", headers=headers_a)
    assert apps_a.status_code == 200
    assert apps_a.json()["total"] == 1
    assert apps_a.json()["summary"]["selected"] == 1

    # User B cannot see, patch, or delete User A's application
    apps_b = client.get("/api/v1/applications", headers=headers_b)
    assert apps_b.status_code == 200
    assert apps_b.json()["total"] == 0

    patch_b = client.patch(
        f"/api/v1/applications/{app_id}",
        headers=headers_b,
        json={"status": "rejected"},
    )
    assert patch_b.status_code == 404

    delete_b = client.delete(f"/api/v1/applications/{app_id}", headers=headers_b)
    assert delete_b.status_code == 404

    # User A can unsave and delete their own application
    unsave_a = client.delete("/api/v1/jobs/role-001/save", headers=headers_a)
    assert unsave_a.status_code == 200

    delete_a = client.delete(f"/api/v1/applications/{app_id}", headers=headers_a)
    assert delete_a.status_code == 200
