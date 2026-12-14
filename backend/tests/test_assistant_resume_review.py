"""Tests for grounded, context-aware resume review chatbot responses."""

from __future__ import annotations

import pytest

from app.core.config import Settings
from app.schemas.assistant import AssistantChatRequest, AssistantContext
from app.services import assistant_service
from tests.conftest import register_user


def _auth_headers(client, full_name: str) -> dict[str, str]:
    session = register_user(client, full_name=full_name)
    return {"Authorization": f"Bearer {session['access_token']}"}


def test_fresher_resume_review_avoids_senior_advice_and_already_present_skills(client):
    headers = _auth_headers(client, "Fresher Student")
    client.patch(
        "/api/v1/profiles/me",
        headers=headers,
        json={"target_role": "Frontend Developer", "skills": ["React", "HTML/CSS"]},
    )

    fresher_resume = (
        b"Riya Sharma\n"
        b"Email: riya@example.com | Phone: +1 555 010 2233\n"
        b"Education: B.Tech Computer Science Undergraduate (Expected 2027)\n"
        b"Projects:\n"
        b"- Campus Event Tracker: Built a responsive web app using React and HTML/CSS with Git.\n"
        b"Skills: HTML/CSS, JavaScript, React, Git\n"
    )
    uploaded = client.post(
        "/api/v1/resumes/analyze",
        headers=headers,
        files={"file": ("riya_fresher.txt", fresher_resume, "text/plain")},
    )
    assert uploaded.status_code == 200
    ats_score = uploaded.json()["analysis"]["ats_score"]

    res = client.post(
        "/api/v1/assistant/chat",
        headers=headers,
        json={
            "message": "Explain my ATS score and review my resume for Frontend Developer",
            "history": [],
            "context": {
                "target_role": "Frontend Developer",
                "job_description": "Seeking a Junior Frontend Developer with React, TypeScript, HTML/CSS, JavaScript, and Testing.",
            },
        },
    )
    assert res.status_code == 200
    reply = res.json()["reply"]

    # Clean Markdown headings & bullets
    assert "## ATS Score Overview" in reply
    assert "## Missing Skills vs. Missing Evidence" in reply
    assert str(ats_score) in reply
    assert "fresher" in reply.lower()

    # Must NOT advise freshers to trim >5 years of history or claim senior experience
    assert "older than ~5 years" not in reply.lower()
    assert "guaranteed" not in reply.lower()

    # React, HTML/CSS, JavaScript are already in the resume -> must NOT be in Missing skills line
    missing_line = next(
        (line for line in reply.splitlines() if "Missing skills for" in line),
        "",
    )
    assert "TypeScript" in missing_line
    assert "Testing" in missing_line
    assert "React" not in missing_line
    assert "JavaScript" not in missing_line


def test_experienced_resume_and_missing_evidence_distinction(client):
    headers = _auth_headers(client, "Senior Engineer")

    experienced_resume = (
        b"Marcus Vance\n"
        b"Email: marcus@example.com | Phone: +1 555 889 4411 | https://github.com/mvance\n"
        b"Summary: Backend Engineer with 6 years of production experience.\n"
        b"Experience:\n"
        b"- Designed and shipped high-throughput Python and FastAPI microservices handling 40k requests.\n"
        b"- Managed PostgreSQL migrations and reduced query latency by 35% (2020 - 2026).\n"
        b"Education:\n"
        b"Bachelor of Science in Software Engineering\n"
        b"Skills: Python, FastAPI, PostgreSQL, Docker, Redis, Git\n"
    )
    uploaded = client.post(
        "/api/v1/resumes/analyze",
        headers=headers,
        files={"file": ("marcus_senior.txt", experienced_resume, "text/plain")},
    )
    assert uploaded.status_code == 200

    # Ask about Data Engineer JD where Docker/Redis are only listed in Skills (missing evidence)
    # and Cloud (AWS) / dbt are genuinely missing skills.
    res = client.post(
        "/api/v1/assistant/chat",
        headers=headers,
        json={
            "message": "Compare my resume to this job description",
            "history": [],
            "context": {
                "job_title": "Senior Backend & Data Platform Engineer",
                "job_description": "Required: Python, FastAPI, PostgreSQL, Docker, Cloud (AWS), dbt.",
            },
        },
    )
    assert res.status_code == 200
    reply = res.json()["reply"]

    assert "mid" in reply.lower() or "senior" in reply.lower()
    missing_skills_line = next(
        (line for line in reply.splitlines() if "Missing skills for" in line),
        "",
    )
    missing_evidence_line = next(
        (line for line in reply.splitlines() if "Missing evidence" in line),
        "",
    )
    assert "Cloud (AWS)" in missing_skills_line or "dbt" in missing_skills_line
    # Docker is listed in Skills without experience-bullet narrative -> flagged as missing evidence, NOT missing skill
    assert "Docker" not in missing_skills_line
    assert "Docker" in missing_evidence_line


def test_assistant_resume_context_is_user_isolated(client):
    headers_a = _auth_headers(client, "User Alpha")
    headers_b = _auth_headers(client, "User Beta")

    client.post(
        "/api/v1/resumes/analyze",
        headers=headers_a,
        files={
            "file": (
                "alpha.txt",
                b"Alpha Dev\nEmail: alpha@example.com\nProjects:\n- Built Kubernetes cluster automation with Terraform and Python.\nSkills: Python, Kubernetes, Terraform\n",
                "text/plain",
            )
        },
    )

    # User B has no resume -> must NOT receive Alpha's Kubernetes/Terraform details
    res_b = client.post(
        "/api/v1/assistant/chat",
        headers=headers_b,
        json={"message": "Review my resume", "history": []},
    )
    assert res_b.status_code == 200
    reply_b = res_b.json()["reply"]
    assert "Kubernetes" not in reply_b
    assert "Terraform" not in reply_b
    assert "No ATS score" in reply_b or "No parsed resume" in reply_b


@pytest.mark.asyncio
async def test_groq_receives_grounded_context_and_sanitizes_markdown(monkeypatch):
    captured: dict = {}

    class FakeResponse:
        status_code = 200
        headers: dict = {}
        text = ""

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {
                "choices": [
                    {
                        "message": {
                            "content": (
                                "## ATS Score Breakdown 🚀\n"
                                "• **Your resume uses Python and SQL effectively in your analytics project.**\n\n\n"
                                "* Add Tableau only if you learn it; do not fabricate experience."
                            )
                        }
                    }
                ]
            }

    class FakeClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args) -> None:
            return None

        async def post(self, url, headers=None, json=None):
            captured["json"] = json
            return FakeResponse()

    monkeypatch.setattr(assistant_service.httpx, "AsyncClient", FakeClient)

    request = AssistantChatRequest(
        message="Review my resume for Data Analyst",
        context=AssistantContext(
            target_role="Data Analyst",
            job_title="Data Analyst",
            job_description="Required: SQL, Python, Data Visualization, Tableau.",
            resume_text=(
                "Samira Patel\nsamira@example.com\n"
                "Projects:\n- Retail Sales Analysis: Built SQL and Python notebooks for sales trends.\n"
                "Skills: SQL, Python, Excel\n"
            ),
        ),
    )

    result = await assistant_service.get_assistant_reply(
        request, Settings(groq_api_key="test-key")
    )
    assert result["mode"] == "ai"

    # Grounded system context includes detected skills, JD missing skills, and project snippet
    system_context = captured["json"]["messages"][1]["content"]
    assert "Resume detected skills (DO NOT report these as missing):" in system_context
    assert "Python" in system_context
    assert "Missing target skills" in system_context
    assert "Tableau" in system_context
    assert "Retail Sales Analysis" in system_context

    # Post-processing strips emojis, normalizes bullets to `- `, removes excessive bolding & blank lines
    reply = result["reply"]
    assert "🚀" not in reply
    assert "\n\n\n" not in reply
    assert "- Your resume uses Python and SQL effectively in your analytics project." in reply
    assert "- Add Tableau only if you learn it; do not fabricate experience." in reply


def test_chat_generates_markdown_tables_when_requested(client):
    headers = _auth_headers(client, "Table Requester")
    resume_bytes = (
        b"Kiran Rao\n"
        b"Email: kiran@example.com | Phone: +1 555 222 3344\n"
        b"Projects:\n"
        b"- Inventory API: Built REST APIs with Python and FastAPI.\n"
        b"Skills: Python, FastAPI, Docker\n"
    )
    uploaded = client.post(
        "/api/v1/resumes/analyze",
        headers=headers,
        files={"file": ("kiran.txt", resume_bytes, "text/plain")},
    )
    assert uploaded.status_code == 200

    # 1. Skill comparison table
    skills_table = client.post(
        "/api/v1/assistant/chat",
        headers=headers,
        json={
            "message": "Create a comparison table of my skills against this job description",
            "history": [],
            "context": {
                "job_title": "Backend Engineer",
                "job_description": "Required: Python, FastAPI, PostgreSQL, Docker.",
            },
        },
    )
    assert skills_table.status_code == 200
    reply1 = skills_table.json()["reply"]
    assert "| Skill / Area | Status | Evidence & Next Step |" in reply1
    assert "| --- | --- | --- |" in reply1
    assert "| Python | Demonstrated in resume |" in reply1
    assert "| Docker | Missing evidence |" in reply1
    assert "| PostgreSQL | Missing skill |" in reply1

    # 2. ATS breakdown table
    ats_table = client.post(
        "/api/v1/assistant/chat",
        headers=headers,
        json={"message": "Show my ATS score breakdown in a table", "history": []},
    )
    assert ats_table.status_code == 200
    reply2 = ats_table.json()["reply"]
    assert "| Factor | Current Status | Grounded Action |" in reply2
    assert "| Online Links |" in reply2

    # 3. Study plan table
    plan_table = client.post(
        "/api/v1/assistant/chat",
        headers=headers,
        json={"message": "Create a 4-week study plan table for Backend Engineer", "history": []},
    )
    assert plan_table.status_code == 200
    reply3 = plan_table.json()["reply"]
    assert "| Phase | Focus Area | Concrete Action |" in reply3
    assert "| Week 1 |" in reply3

