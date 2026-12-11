"""Tests for jobs, skills, assistant, roadmaps, calendar and analytics."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from app.core.config import Settings
from app.schemas.assistant import AssistantChatRequest, AssistantContext
from app.services import assistant_service


def test_job_recommendations_are_ranked(client, headers):
    response = client.get(
        "/api/v1/jobs/recommendations",
        headers=headers,
        params={"skills": "React,TypeScript,HTML/CSS,Git", "remote": "true"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["total"] >= 1
    assert body["profile_skills"] == ["React", "TypeScript", "HTML/CSS", "Git"]
    scores = [job["match_score"] for job in body["jobs"]]
    assert scores == sorted(scores, reverse=True)
    assert all(job["remote"] for job in body["jobs"])
    assert body["jobs"][0]["match_score"] > 0
    assert "Curated sample roles" in body["disclaimer"]


def test_job_filters_and_validation(client, headers):
    filtered = client.get(
        "/api/v1/jobs/recommendations",
        headers=headers,
        params={"level": "entry", "search": "frontend"},
    )
    assert filtered.status_code == 200
    assert all(job["level"] == "entry" for job in filtered.json()["jobs"])

    invalid = client.get(
        "/api/v1/jobs/recommendations",
        headers=headers,
        params={"level": "principal"},
    )
    assert invalid.status_code == 422


def test_roles_and_skill_gap(client, headers):
    roles = client.get("/api/v1/skills/roles", headers=headers)
    assert roles.status_code == 200
    assert roles.json()["total"] >= 8

    gap = client.get(
        "/api/v1/skills/gap",
        headers=headers,
        params={
            "role": "Frontend Developer",
            "skills": "HTML/CSS,JavaScript,TypeScript,React,Git",
        },
    )
    assert gap.status_code == 200
    body = gap.json()
    assert body["role"]["name"] == "Frontend Developer"
    assert 0 < body["readiness_score"] < 100
    assert body["gaps"]
    assert body["recommended_focus"]
    assert body["gaps"][0]["resources"]

    unknown = client.get(
        "/api/v1/skills/gap", headers=headers, params={"role": "Space Cowboy"}
    )
    assert unknown.status_code == 404


def test_assistant_guided_mode(client, headers):
    response = client.post(
        "/api/v1/assistant/chat",
        headers=headers,
        json={
            "message": "How can I improve my resume?",
            "history": [],
            "context": {
                "target_role": "Frontend Developer",
                "skills": ["React", "CSS"],
                "recent_resume_score": 62,
            },
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "guided"
    assert "62" in body["reply"]
    assert body["suggested_prompts"]
    assert body["disclaimer"]

    invalid = client.post(
        "/api/v1/assistant/chat", headers=headers, json={"message": ""}
    )
    assert invalid.status_code == 422


@pytest.mark.asyncio
async def test_assistant_uses_groq_when_configured(monkeypatch):
    captured: dict = {}

    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {"choices": [{"message": {"content": "Focus on TypeScript next."}}]}

    class FakeClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args) -> None:
            return None

        async def post(self, url, headers=None, json=None):
            captured["url"] = url
            captured["headers"] = headers
            captured["json"] = json
            return FakeResponse()

    monkeypatch.setattr(assistant_service.httpx, "AsyncClient", FakeClient)

    settings = Settings(groq_api_key="test-groq-key")
    result = await assistant_service.get_assistant_reply(
        AssistantChatRequest(
            message="What should I learn next?",
            context=AssistantContext(
                target_role="Frontend Developer", skills=["React", "CSS"]
            ),
        ),
        settings,
    )

    assert result["mode"] == "ai"
    assert result["reply"] == "Focus on TypeScript next."
    assert captured["url"] == "https://api.groq.com/openai/v1/chat/completions"
    assert captured["headers"]["Authorization"] == "Bearer test-groq-key"
    assert captured["json"]["model"] == "openai/gpt-oss-120b"
    assert captured["json"]["messages"][-1] == {
        "role": "user",
        "content": "What should I learn next?",
    }


@pytest.mark.asyncio
async def test_assistant_falls_back_when_groq_fails(monkeypatch):
    class FailingClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args) -> None:
            return None

        async def post(self, *args, **kwargs):
            raise RuntimeError("provider unavailable")

    monkeypatch.setattr(assistant_service.httpx, "AsyncClient", FailingClient)

    result = await assistant_service.get_assistant_reply(
        AssistantChatRequest(message="How should I prepare for interviews?"),
        Settings(groq_api_key="test-groq-key"),
    )

    assert result["mode"] == "guided"
    assert "Interview preparation" in result["reply"]


def test_roadmap_generation_and_progress(client, headers):
    generated = client.post(
        "/api/v1/roadmaps/generate",
        headers=headers,
        json={
            "target_role": "Frontend Developer",
            "current_skills": ["HTML/CSS", "Git"],
            "hours_per_week": 6,
        },
    )
    assert generated.status_code == 200
    body = generated.json()
    assert body["persisted"] is True
    assert body["id"]
    assert len(body["stages"]) >= 3
    assert body["total_tasks"] > 0
    assert body["completed_tasks"] == 0

    first_task = body["stages"][0]["tasks"][0]["id"]
    updated = client.patch(
        f"/api/v1/roadmaps/{body['id']}/tasks/{first_task}",
        headers=headers,
        json={"completed": True},
    )
    assert updated.status_code == 200
    assert updated.json()["completed_tasks"] == 1
    assert updated.json()["progress_pct"] > 0

    latest = client.get("/api/v1/roadmaps/latest", headers=headers)
    assert latest.status_code == 200
    assert latest.json()["id"] == body["id"]

    listed = client.get("/api/v1/roadmaps", headers=headers)
    assert listed.status_code == 200
    assert listed.json()["total"] >= 1


def test_roadmap_supports_unknown_role_generic_plan(client, headers):
    response = client.post(
        "/api/v1/roadmaps/generate",
        headers=headers,
        json={"target_role": "AI Solutions Architect", "current_skills": [], "hours_per_week": 10},
    )
    assert response.status_code == 200
    assert response.json()["target_role"] == "AI Solutions Architect"
    assert len(response.json()["stages"]) == 3


def test_calendar_crud_and_validation(client, headers):
    event_date = (date.today() + timedelta(days=3)).isoformat()
    created = client.post(
        "/api/v1/calendar/events",
        headers=headers,
        json={
            "title": "Practice mock interview",
            "description": "Behavioural round",
            "event_date": event_date,
            "start_time": "10:00:00",
            "end_time": "11:00:00",
            "event_type": "interview",
        },
    )
    assert created.status_code == 201
    event = created.json()
    assert event["title"] == "Practice mock interview"
    assert event["completed"] is False

    start = (date.today() - timedelta(days=1)).isoformat()
    end = (date.today() + timedelta(days=10)).isoformat()
    listed = client.get(
        "/api/v1/calendar/events",
        headers=headers,
        params={"start": start, "end": end},
    )
    assert listed.status_code == 200
    assert listed.json()["total"] == 1

    updated = client.patch(
        f"/api/v1/calendar/events/{event['id']}",
        headers=headers,
        json={"completed": True},
    )
    assert updated.status_code == 200
    assert updated.json()["completed"] is True

    bad_times = client.post(
        "/api/v1/calendar/events",
        headers=headers,
        json={
            "title": "Bad times",
            "event_date": event_date,
            "start_time": "12:00:00",
            "end_time": "11:00:00",
        },
    )
    assert bad_times.status_code == 422

    deleted = client.delete(
        f"/api/v1/calendar/events/{event['id']}", headers=headers
    )
    assert deleted.status_code == 200
    assert deleted.json()["message"] == "Event deleted"


def test_calendar_is_scoped_to_user(client, headers):
    from tests.conftest import auth_headers

    event = client.post(
        "/api/v1/calendar/events",
        headers=headers,
        json={
            "title": "Private event",
            "event_date": (date.today() + timedelta(days=1)).isoformat(),
        },
    ).json()

    other_headers = auth_headers()
    listed = client.get("/api/v1/calendar/events", headers=other_headers)
    assert listed.status_code == 200
    assert listed.json()["total"] == 0

    forbidden = client.delete(
        f"/api/v1/calendar/events/{event['id']}", headers=other_headers
    )
    assert forbidden.status_code == 404


def test_analytics_summary(client, headers):
    # Create some data first.
    client.patch(
        "/api/v1/profiles/me",
        headers=headers,
        json={
            "full_name": "Ada Lovelace",
            "headline": "Engineer",
            "target_role": "Frontend Developer",
            "location": "Remote",
            "bio": "Career switcher",
            "skills": ["React", "TypeScript", "CSS"],
        },
    )
    client.post(
        "/api/v1/roadmaps/generate",
        headers=headers,
        json={"target_role": "Frontend Developer", "current_skills": ["React"]},
    )
    client.post(
        "/api/v1/calendar/events",
        headers=headers,
        json={
            "title": "Learn testing",
            "event_date": (date.today() + timedelta(days=2)).isoformat(),
            "event_type": "learning",
        },
    )

    response = client.get("/api/v1/analytics/summary", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["profile_completion"] >= 70
    assert body["skills_tracked"] == 3
    assert body["target_role"] == "Frontend Developer"
    assert body["roadmap"]["active"] is True
    assert body["roadmap"]["total_tasks"] > 0
    assert body["calendar"]["upcoming_count"] >= 1
    assert len(body["activity"]) == 6
    assert body["recommendations"]
    assert any(item["category"] == "Frontend" for item in body["skill_breakdown"])
