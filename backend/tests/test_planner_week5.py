"""Week 5 tests: AI Skill Gap Analyzer, Verified Courses & Dynamic Learning Planner."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock

from app.db.sql import split_sql_statements
from app.schemas.planner import (
    AIProjectSuggestion,
    GroqContextualTipPayload,
    GroqDailyTaskPayload,
    GroqModulePayload,
    GroqRoadmapPayload,
    GroqSkillAnalysisPayload,
)
from app.services.groq_service import (
    GroqService,
    GroqStructuredResult,
    GroqValidationError,
    TokenUsage,
)
from tests.conftest import auth_headers, register_user


def test_week5_sql_migration_splits_cleanly():
    sql_path = (
        Path(__file__).resolve().parents[1]
        / "db"
        / "migrations"
        / "0006_skill_gap_learning_planner.sql"
    )
    sql = sql_path.read_text(encoding="utf-8")
    statements = split_sql_statements(sql)
    assert len(statements) >= 10
    joined = "\n".join(statements).lower()
    for table in (
        "public.courses",
        "public.skill_assessments",
        "public.learning_roadmaps",
        "public.roadmap_modules",
        "public.user_progress",
    ):
        assert table in joined


def test_week5_endpoints_require_authentication(client):
    assert client.get("/api/v1/planner/skills/analysis?role=Backend+Developer").status_code == 401
    assert client.get("/api/v1/planner/skills/assessments").status_code == 401
    assert client.get("/api/v1/planner/courses").status_code == 401
    assert client.get("/api/v1/planner/roadmaps").status_code == 401


def test_skill_classification_and_no_resume_only_inference(client):
    user = register_user(client)
    headers = auth_headers(user["access_token"])

    # Upload a resume mentioning Python and FastAPI ONLY as keywords (no assessment yet).
    resume_bytes = (
        b"Alex Developer\nalex@example.com\n"
        b"Skills: Python, FastAPI, SQL, Docker\n"
        b"Projects: Built a small demo app.\n"
    )
    upload = client.post(
        "/api/v1/resumes/analyze",
        headers=headers,
        files={"file": ("alex.txt", resume_bytes, "text/plain")},
    )
    assert upload.status_code == 200, upload.text

    res = client.get(
        "/api/v1/planner/skills/analysis",
        headers=headers,
        params={"role": "Backend Developer", "include_ai": "false"},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    by_skill = {item["skill"]: item for item in body["skills"]}

    # Resume keywords MUST NOT be inferred as Intermediate or Strong!
    for kw in ("Python", "FastAPI", "SQL", "Docker"):
        assert by_skill[kw]["current_proficiency"] == "beginner"
        assert by_skill[kw]["proficiency_source"] == "resume_unverified"
        assert by_skill[kw]["needs_confirmation"] is True
        assert by_skill[kw]["resume_mentioned"] is True

    assert body["counts"]["strong"] == 0
    assert body["counts"]["intermediate"] == 0
    assert body["counts"]["unconfirmed"] >= 4
    assert body["counts"]["missing"] >= 1
    initial_readiness = body["readiness_score"]

    # Confirm proficiency via PUT /skills/assessments.
    update = client.put(
        "/api/v1/planner/skills/assessments",
        headers=headers,
        json={
            "assessments": [
                {"skill": "Python", "proficiency": "strong", "evidence_notes": "3 backend services"},
                {"skill": "SQL", "proficiency": "intermediate", "evidence_notes": "Joins & indexes"},
                {"skill": "PostgreSQL", "proficiency": "missing"},
            ]
        },
    )
    assert update.status_code == 200, update.text
    assert update.json()["total"] == 3

    after = client.get(
        "/api/v1/planner/skills/analysis",
        headers=headers,
        params={"role": "Backend Developer", "include_ai": "false"},
    )
    assert after.status_code == 200
    after_body = after.json()
    after_map = {item["skill"]: item for item in after_body["skills"]}
    assert after_map["Python"]["current_proficiency"] == "strong"
    assert after_map["Python"]["user_confirmed"] is True
    assert after_map["SQL"]["current_proficiency"] == "intermediate"
    assert after_map["PostgreSQL"]["current_proficiency"] == "missing"
    assert after_body["readiness_score"] > initial_readiness


def test_verified_courses_catalog_covers_all_types(client):
    user = register_user(client)
    headers = auth_headers(user["access_token"])

    res = client.get("/api/v1/planner/courses", headers=headers, params={"limit": 200})
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["total"] >= 40
    types = {item["resource_type"] for item in data["items"]}
    assert {"docs", "course", "youtube", "tutorial", "project"}.issubset(types)
    assert all(item["verified"] is True and item["url"].startswith("https://") for item in data["items"])

    yt = client.get(
        "/api/v1/planner/courses",
        headers=headers,
        params={"resource_type": "youtube"},
    )
    assert yt.status_code == 200
    assert yt.json()["total"] >= 4
    assert all(item["resource_type"] == "youtube" for item in yt.json()["items"])


def test_groq_roadmap_generation_and_backend_authoritative_scores(client, monkeypatch):
    user = register_user(client)
    headers = auth_headers(user["access_token"])

    monkeypatch.setenv("GROQ_API_KEY", "test-groq-key")
    from app.core.config import get_settings

    get_settings.cache_clear()

    async def fake_structured(self, messages, response_model, **kwargs):
        if response_model is GroqSkillAnalysisPayload:
            return GroqStructuredResult(
                data=GroqSkillAnalysisPayload(
                    missing_technical_skills=["FastAPI", "Docker"],
                    weak_areas=["Testing"],
                    readiness_summary="Solid Python foundation; focus on FastAPI and SQL next.",
                    priority_skills=["FastAPI", "PostgreSQL", "Docker"],
                    recommended_projects=[
                        AIProjectSuggestion(
                            title="Async Task API",
                            description="Build a tested FastAPI service backed by PostgreSQL.",
                            skills_practiced=["FastAPI", "PostgreSQL"],
                            difficulty="intermediate",
                            estimated_hours=12,
                        )
                    ],
                    contextual_recommendations=["Build API endpoints with pytest coverage."],
                ),
                model="mock-groq-model",
                usage=TokenUsage(prompt_tokens=100, completion_tokens=80, total_tokens=180),
            )
        if response_model is GroqRoadmapPayload:
            return GroqStructuredResult(
                data=GroqRoadmapPayload(
                    title="AI Tailored Backend Sprint",
                    summary="Focused 3-week sprint aligned to your gaps.",
                    modules=[
                        GroqModulePayload(
                            week_number=1,
                            title="Week 1: FastAPI Core",
                            weekly_goal="Build CRUD APIs with validation.",
                            focus_skills=["FastAPI"],
                            daily_tasks=[
                                GroqDailyTaskPayload(
                                    day="Day 1 (Mon)",
                                    title="Read FastAPI routing docs",
                                    skill="FastAPI",
                                    duration_minutes=60,
                                    kind="learn",
                                ),
                                GroqDailyTaskPayload(
                                    day="Day 2 (Tue)",
                                    title="Build CRUD endpoints",
                                    skill="FastAPI",
                                    duration_minutes=90,
                                    kind="practice",
                                ),
                            ],
                            practical_exercises=["Add Pydantic validation tests."],
                            project_milestone="Working FastAPI notes API.",
                        ),
                        GroqModulePayload(
                            week_number=2,
                            title="Week 2: PostgreSQL",
                            weekly_goal="Model relational schemas and indexes.",
                            focus_skills=["PostgreSQL"],
                            daily_tasks=[
                                GroqDailyTaskPayload(
                                    day="Day 1 (Mon)",
                                    title="Practice joins and indexes",
                                    skill="PostgreSQL",
                                    duration_minutes=60,
                                    kind="practice",
                                ),
                            ],
                            practical_exercises=["Write EXPLAIN query comparison."],
                            project_milestone="Indexed Postgres schema.",
                        ),
                        GroqModulePayload(
                            week_number=3,
                            title="Week 3: Docker & Ship",
                            weekly_goal="Containerize and document your service.",
                            focus_skills=["Docker"],
                            daily_tasks=[
                                GroqDailyTaskPayload(
                                    day="Day 1 (Mon)",
                                    title="Write Dockerfile and Compose",
                                    skill="Docker",
                                    duration_minutes=60,
                                    kind="project",
                                ),
                            ],
                            practical_exercises=["Run app cleanly in container."],
                            project_milestone="Dockerized portfolio API.",
                        ),
                    ],
                ),
                model="mock-groq-model",
                usage=TokenUsage(prompt_tokens=200, completion_tokens=220, total_tokens=420),
            )
        if response_model is GroqContextualTipPayload:
            return GroqStructuredResult(
                data=GroqContextualTipPayload(
                    contextual_recommendations=["Great progress — move onto PostgreSQL indexing next."]
                ),
                model="mock-groq-model",
                usage=TokenUsage(prompt_tokens=50, completion_tokens=20, total_tokens=70),
            )
        raise AssertionError(f"Unexpected model: {response_model}")

    monkeypatch.setattr(GroqService, "structured_completion_with_usage", fake_structured)
    try:
        gen = client.post(
            "/api/v1/planner/roadmaps/generate",
            headers=headers,
            json={
                "target_role": "Backend Developer",
                "hours_per_week": 8,
                "duration_weeks": 3,
                "career_priorities": ["job_readiness", "portfolio_projects"],
                "include_ai": True,
            },
        )
        assert gen.status_code == 201, gen.text
        roadmap = gen.json()
        assert roadmap["generation_mode"] == "ai"
        assert roadmap["generation_model"] == "mock-groq-model"
        assert roadmap["title"] == "AI Tailored Backend Sprint"
        assert roadmap["progress_pct"] == 0
        assert len(roadmap["modules"]) == 3
        # Courses MUST be resolved from verified catalog even though mock LLM returned none.
        assert len(roadmap["modules"][0]["courses"]) >= 1
        assert all(c["verified"] for c in roadmap["modules"][0]["courses"])
    finally:
        monkeypatch.setenv("GROQ_API_KEY", "")
        get_settings.cache_clear()


def test_invalid_llm_output_falls_back_gracefully(client, monkeypatch):
    user = register_user(client)
    headers = auth_headers(user["access_token"])

    monkeypatch.setenv("GROQ_API_KEY", "test-groq-key")
    from app.core.config import get_settings

    get_settings.cache_clear()

    mock_fail = AsyncMock(side_effect=GroqValidationError("Invalid JSON schema"))
    monkeypatch.setattr(GroqService, "structured_completion_with_usage", mock_fail)
    try:
        analysis = client.get(
            "/api/v1/planner/skills/analysis",
            headers=headers,
            params={"role": "Frontend Developer", "include_ai": "true"},
        )
        assert analysis.status_code == 200
        assert analysis.json()["ai_analysis"]["mode"] == "deterministic"

        gen = client.post(
            "/api/v1/planner/roadmaps/generate",
            headers=headers,
            json={
                "target_role": "Frontend Developer",
                "hours_per_week": 6,
                "duration_weeks": 4,
                "career_priorities": ["fundamentals"],
                "include_ai": True,
            },
        )
        assert gen.status_code == 201
        assert gen.json()["generation_mode"] == "deterministic"
        assert len(gen.json()["modules"]) == 4
    finally:
        monkeypatch.setenv("GROQ_API_KEY", "")
        get_settings.cache_clear()


def test_dynamic_progress_regeneration_and_user_isolation(client):
    alice = register_user(client, full_name="Alice")
    bob = register_user(client, full_name="Bob")
    alice_h = auth_headers(alice["access_token"])
    bob_h = auth_headers(bob["access_token"])

    gen = client.post(
        "/api/v1/planner/roadmaps/generate",
        headers=alice_h,
        json={
            "target_role": "Backend Developer",
            "hours_per_week": 6,
            "duration_weeks": 3,
            "career_priorities": ["job_readiness"],
            "include_ai": False,
        },
    )
    assert gen.status_code == 201, gen.text
    roadmap = gen.json()
    rid = roadmap["id"]
    first_mod = roadmap["modules"][0]
    first_skill = first_mod["focus_skills"][0]

    # Complete all tasks targeting first_skill inside the roadmap.
    target_tasks = [
        (mod["id"], task["id"])
        for mod in roadmap["modules"]
        for task in mod["daily_tasks"]
        if task["skill"].lower() == first_skill.lower()
    ]
    assert len(target_tasks) >= 1

    last_update = None
    for mod_id, task_id in target_tasks:
        resp = client.patch(
            f"/api/v1/planner/roadmaps/{rid}/modules/{mod_id}/topics/{task_id}",
            headers=alice_h,
            json={"completed": True, "hours_spent": 1.5, "notes": "Done!", "include_ai_recommendations": False},
        )
        assert resp.status_code == 200, resp.text
        last_update = resp.json()

    assert last_update is not None
    assert last_update["roadmap"]["progress_pct"] > 0
    assert first_skill in last_update["promoted_skills"]
    assert last_update["recalculated_readiness_score"] > 0
    assert isinstance(last_update["contextual_recommendations"], list)
    assert len(last_update["contextual_recommendations"]) >= 1

    # Bob MUST NOT access Alice's roadmap or assessments.
    assert client.get(f"/api/v1/planner/roadmaps/{rid}", headers=bob_h).status_code == 404
    assert client.delete(f"/api/v1/planner/roadmaps/{rid}", headers=bob_h).status_code == 404
    assert client.post(f"/api/v1/planner/roadmaps/{rid}/regenerate", headers=bob_h, json={}).status_code == 404
    bob_assessments = client.get("/api/v1/planner/skills/assessments", headers=bob_h)
    assert bob_assessments.status_code == 200
    assert bob_assessments.json()["total"] == 0

    # Alice regenerates her roadmap around remaining gaps -> version increments to 2.
    regen = client.post(
        f"/api/v1/planner/roadmaps/{rid}/regenerate",
        headers=alice_h,
        json={"hours_per_week": 10, "duration_weeks": 4, "include_ai": False},
    )
    assert regen.status_code == 200, regen.text
    v2 = regen.json()
    assert v2["version"] == 2
    assert v2["hours_per_week"] == 10
    assert v2["duration_weeks"] == 4
    assert v2["is_active"] is True

    all_roadmaps = client.get("/api/v1/planner/roadmaps", headers=alice_h)
    assert all_roadmaps.status_code == 200
    assert all_roadmaps.json()["total"] == 2
    old_row = next(r for r in all_roadmaps.json()["items"] if r["id"] == rid)
    assert old_row["is_active"] is False
    assert old_row["status"] == "archived"

    # Persistence check: latest returns v2.
    latest = client.get("/api/v1/planner/roadmaps/latest", headers=alice_h)
    assert latest.status_code == 200
    assert latest.json()["id"] == v2["id"]
