"""Week 6 tests: Smart Calendar, AI Timetable, Notifications, Analytics, Security & E2E integration."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.core.rate_limit import SlidingWindowRateLimiter
from app.db.sql import split_sql_statements
from app.schemas.calendar import GroqTimetablePayload, GroqTimetableTaskSuggestion
from app.services.groq_service import GroqRateLimitError, GroqTimeoutError, GroqValidationError
from tests.conftest import register_user


def _user_headers(client: TestClient) -> dict[str, str]:
    auth = register_user(client)
    return {"Authorization": f"Bearer {auth['access_token']}"}


def test_week6_migration_sql_splits_cleanly() -> None:
    sql_path = (
        Path(__file__).resolve().parents[1]
        / "db"
        / "migrations"
        / "0007_smart_calendar_notifications.sql"
    )
    statements = split_sql_statements(sql_path.read_text(encoding="utf-8"))
    joined = "\n".join(statements).lower()
    assert "user_preferences" in joined
    assert "study_sessions" in joined
    assert "notifications" in joined
    assert "alter table public.calendar_events" in joined
    assert len(statements) >= 15


def test_week6_routes_require_authentication(client: TestClient) -> None:
    for method, url in (
        ("GET", "/api/v1/calendar/preferences"),
        ("PUT", "/api/v1/calendar/preferences"),
        ("GET", "/api/v1/calendar/sessions"),
        ("POST", "/api/v1/calendar/timetable/generate"),
        ("POST", "/api/v1/calendar/timetable/recover-missed"),
        ("GET", "/api/v1/notifications"),
        ("POST", "/api/v1/notifications/sync"),
        ("POST", "/api/v1/notifications/read-all"),
    ):
        resp = client.request(method, url)
        assert resp.status_code == 401, f"{method} {url} -> {resp.status_code}"


def test_preferences_and_timezone_validation(client: TestClient) -> None:
    headers = _user_headers(client)
    initial = client.get("/api/v1/calendar/preferences", headers=headers)
    assert initial.status_code == 200
    assert initial.json()["timezone"] == "UTC"

    bad = client.put(
        "/api/v1/calendar/preferences",
        headers=headers,
        json={"timezone": "Mars/Olympus_Mons"},
    )
    assert bad.status_code == 422

    updated = client.put(
        "/api/v1/calendar/preferences",
        headers=headers,
        json={
            "timezone": "Asia/Kolkata",
            "daily_study_hours": 3.0,
            "weekly_study_hours": 15,
            "preferred_study_days": ["mon", "tue", "wed", "thu", "fri"],
            "preferred_start_time": "17:00",
            "preferred_end_time": "21:00",
            "session_duration_minutes": 60,
            "break_duration_minutes": 15,
            "default_reminder_minutes": 30,
        },
    )
    assert updated.status_code == 200
    data = updated.json()
    assert data["timezone"] == "Asia/Kolkata"
    assert data["daily_study_hours"] == 3.0
    assert data["preferred_study_days"] == ["mon", "tue", "wed", "thu", "fri"]


def test_calendar_overlap_detection_and_reschedule(client: TestClient) -> None:
    headers = _user_headers(client)
    target = (date.today() + timedelta(days=2)).isoformat()

    first = client.post(
        "/api/v1/calendar/events",
        headers=headers,
        json={
            "title": "Existing Interview",
            "event_date": target,
            "start_time": "18:00",
            "end_time": "19:00",
            "event_type": "interview",
            "is_locked": True,
        },
    )
    assert first.status_code == 201
    first_id = first.json()["id"]

    overlap = client.post(
        "/api/v1/calendar/events",
        headers=headers,
        json={
            "title": "Overlapping Study",
            "event_date": target,
            "start_time": "18:30",
            "end_time": "19:30",
            "event_type": "learning",
        },
    )
    assert overlap.status_code == 409

    second = client.post(
        "/api/v1/calendar/events",
        headers=headers,
        json={
            "title": "Non-overlapping Study",
            "event_date": target,
            "start_time": "19:30",
            "end_time": "20:30",
            "event_type": "learning",
        },
    )
    assert second.status_code == 201
    second_id = second.json()["id"]

    bad_move = client.post(
        f"/api/v1/calendar/events/{second_id}/reschedule",
        headers=headers,
        json={"event_date": target, "start_time": "18:15", "end_time": "19:15"},
    )
    assert bad_move.status_code == 409

    good_move = client.post(
        f"/api/v1/calendar/events/{second_id}/reschedule",
        headers=headers,
        json={"event_date": target, "start_time": "20:00", "end_time": "21:00"},
    )
    assert good_move.status_code == 200
    assert good_move.json()["status"] == "rescheduled"
    assert first_id != second_id


def test_ai_timetable_generator_and_failure_fallbacks(client: TestClient) -> None:
    headers = _user_headers(client)
    start_day = date.today() + timedelta(days=1)

    # 1. Create a profile & Week 5 learning roadmap
    client.patch(
        "/api/v1/profiles/me",
        headers=headers,
        json={"target_role": "Backend Developer", "skills": ["Python"]},
    )
    rm = client.post(
        "/api/v1/planner/roadmaps/generate",
        headers=headers,
        json={
            "target_role": "Backend Developer",
            "hours_per_week": 6,
            "duration_weeks": 2,
            "career_priorities": ["interview prep"],
            "include_ai": False,
        },
    )
    assert rm.status_code == 201

    # 2. Add a locked commitment that MUST be preserved
    locked = client.post(
        "/api/v1/calendar/events",
        headers=headers,
        json={
            "title": "System Design Mock Interview",
            "event_date": start_day.isoformat(),
            "start_time": "18:00",
            "end_time": "19:00",
            "event_type": "interview",
            "is_locked": True,
        },
    )
    assert locked.status_code == 201

    # 3. Mock Groq returning structured suggestions
    fake_payload = GroqTimetablePayload(
        strategy_summary="Prioritize SQL & FastAPI fundamentals first.",
        suggestions=[
            GroqTimetableTaskSuggestion(
                task_id="nonexistent-id-ignored",
                priority="high",
                rationale="Should be ignored safely",
                suggested_day_offset=0,
            )
        ],
    )
    from app.services.groq_service import GroqStructuredResult

    with (
        patch("app.services.timetable_service.GroqService.configured", new=True),
        patch(
            "app.services.timetable_service.GroqService.structured_completion_with_usage",
            new=AsyncMock(return_value=GroqStructuredResult(data=fake_payload, model="test-groq")),
        ),
    ):
        gen = client.post(
            "/api/v1/calendar/timetable/generate",
            headers=headers,
            json={
                "start_date": start_day.isoformat(),
                "days": 7,
                "include_ai": True,
                "regenerate": False,
                "preserve_existing": True,
            },
        )
    assert gen.status_code == 200
    body = gen.json()
    assert body["mode"] == "ai"
    assert len(body["created_events"]) > 0
    assert body["preserved_existing_count"] >= 1
    # Verify NO created event overlaps the locked 18:00-19:00 commitment on start_day
    for ev in body["created_events"]:
        if ev["event_date"] == start_day.isoformat():
            assert not (ev["start_time"] < "19:00:00" and ev["end_time"] > "18:00:00")

    # 4. Verify graceful deterministic fallback on Groq failures
    for exc in (
        GroqTimeoutError("timeout"),
        GroqRateLimitError("429"),
        GroqValidationError("bad json"),
    ):
        with (
            patch("app.services.timetable_service.GroqService.configured", new=True),
            patch(
                "app.services.timetable_service.GroqService.structured_completion_with_usage",
                new=AsyncMock(side_effect=exc),
            ),
        ):
            fb = client.post(
                "/api/v1/calendar/timetable/generate",
                headers=headers,
                json={
                    "start_date": start_day.isoformat(),
                    "days": 7,
                    "include_ai": True,
                    "regenerate": True,
                    "preserve_existing": True,
                },
            )
        assert fb.status_code == 200
        fb_body = fb.json()
        assert fb_body["mode"] == "deterministic"
        assert len(fb_body["warnings"]) >= 1

    # Confirm the locked interview survived regeneration!
    events_after = client.get(
        "/api/v1/calendar/events",
        headers=headers,
        params={"start": start_day.isoformat(), "end": (start_day + timedelta(days=7)).isoformat()},
    )
    titles = [e["title"] for e in events_after.json()["items"]]
    assert "System Design Mock Interview" in titles


def test_recover_missed_tasks_and_full_module_integration(client: TestClient) -> None:
    headers = _user_headers(client)
    other_headers = _user_headers(client)

    # 1. Profile + Resume upload
    client.patch(
        "/api/v1/profiles/me",
        headers=headers,
        json={"full_name": "Ada Learner", "target_role": "Backend Developer", "skills": ["Python", "SQL"]},
    )
    resume_text = (
        b"Ada Learner\nada@example.com | +1 555 222 3333\nhttps://github.com/ada\n"
        b"Summary: Backend engineer building Python FastAPI APIs and PostgreSQL databases.\n"
        b"Experience: Built REST APIs improving latency by 40%. Shipped Docker CI/CD pipelines.\n"
        b"Education: B.S. Computer Science.\nSkills: Python, FastAPI, SQL, PostgreSQL, Docker, Git.\n"
    )
    res = client.post(
        "/api/v1/resumes/analyze",
        headers=headers,
        files={"file": ("resume.txt", resume_text, "text/plain")},
    )
    assert res.status_code == 200

    # 2. Skill gap & Roadmap
    gap = client.get("/api/v1/planner/skills/analysis?include_ai=false", headers=headers)
    assert gap.status_code == 200
    rm = client.post(
        "/api/v1/planner/roadmaps/generate",
        headers=headers,
        json={
            "target_role": "Backend Developer",
            "hours_per_week": 6,
            "duration_weeks": 2,
            "career_priorities": ["skills"],
            "include_ai": False,
        },
    )
    assert rm.status_code == 201
    roadmap = rm.json()
    first_mod = roadmap["modules"][0]
    for task in first_mod["daily_tasks"]:
        upd = client.patch(
            f"/api/v1/planner/roadmaps/{roadmap['id']}/modules/{first_mod['id']}/topics/{task['id']}",
            headers=headers,
            json={"completed": True, "hours_spent": 1.0, "include_ai_recommendations": False},
        )
        assert upd.status_code == 200

    # 3. Past-due missed calendar task -> sync creates missed_deadline notification -> recover moves it forward
    yesterday = (date.today() - timedelta(days=2)).isoformat()
    missed = client.post(
        "/api/v1/calendar/events",
        headers=headers,
        json={
            "title": "Missed SQL Practice",
            "event_date": yesterday,
            "start_time": "10:00",
            "end_time": "11:00",
            "event_type": "learning",
        },
    )
    assert missed.status_code == 201
    missed_id = missed.json()["id"]

    # Cross-user isolation check!
    assert (
        client.patch(
            f"/api/v1/calendar/events/{missed_id}",
            headers=other_headers,
            json={"title": "Hacked"},
        ).status_code
        == 404
    )

    notes_resp = client.get("/api/v1/notifications?sync=true", headers=headers)
    assert notes_resp.status_code == 200
    note_types = {n["notification_type"] for n in notes_resp.json()["items"]}
    assert "learning_milestone" in note_types
    assert "missed_deadline" in note_types
    assert notes_resp.json()["unread_count"] >= 2

    # Recover missed task
    rec = client.post(
        "/api/v1/calendar/timetable/recover-missed",
        headers=headers,
        json={"start_date": (date.today() + timedelta(days=1)).isoformat(), "days": 7},
    )
    assert rec.status_code == 200
    assert len(rec.json()["recovered_events"]) == 1
    assert rec.json()["recovered_events"][0]["status"] == "rescheduled"

    # Cross-user notification isolation check
    first_note_id = notes_resp.json()["items"][0]["id"]
    assert (
        client.patch(f"/api/v1/notifications/{first_note_id}/read", headers=other_headers).status_code
        == 404
    )
    assert client.post("/api/v1/notifications/read-all", headers=headers).status_code == 200
    assert client.get("/api/v1/notifications?sync=false", headers=headers).json()["unread_count"] == 0

    # 4. Application status update -> notification + analytics
    jobs = client.get("/api/v1/jobs/recommendations", headers=headers).json()["jobs"]
    assert len(jobs) > 0
    app_resp = client.post(
        "/api/v1/applications",
        headers=headers,
        json={"job_id": jobs[0]["id"], "status": "interviewing"},
    )
    assert app_resp.status_code in (200, 201)

    # 5. Dashboard analytics returns REAL integrated metrics
    summary = client.get("/api/v1/analytics/summary", headers=headers)
    assert summary.status_code == 200
    data = summary.json()
    assert data["resume"]["count"] == 1
    assert data["applications"]["total"] == 1
    assert data["applications"]["interviewing"] == 1
    assert data["learning"]["total_hours"] >= 1.0
    assert data["jobs"]["recommended_count"] >= 1
    assert len(data["weekly_productivity"]) == 6


def test_security_upload_magic_bytes_headers_and_rate_limiter(client: TestClient) -> None:
    headers = _user_headers(client)

    # Fake PDF without %PDF- header must be rejected
    fake_pdf = client.post(
        "/api/v1/resumes/analyze",
        headers=headers,
        files={"file": ("evil.pdf", b"not actually a pdf file content", "application/pdf")},
    )
    assert fake_pdf.status_code == 422

    # Security headers present
    health = client.get("/health/live")
    assert health.status_code == 200
    assert health.headers.get("X-Content-Type-Options") == "nosniff"
    assert health.headers.get("X-Frame-Options") == "DENY"
    assert health.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"

    # Readiness endpoint works
    ready = client.get("/health/ready")
    assert ready.status_code == 200

    # Sliding-window rate limiter unit check
    limiter = SlidingWindowRateLimiter()
    assert limiter.check("ai", "1.2.3.4", limit=2, window_seconds=60)[0] is True
    assert limiter.check("ai", "1.2.3.4", limit=2, window_seconds=60)[0] is True
    allowed, remaining, retry_after = limiter.check("ai", "1.2.3.4", limit=2, window_seconds=60)
    assert allowed is False
    assert remaining == 0
    assert retry_after >= 1


def test_assistant_postprocess_reply_fixes_eval_bugs() -> None:
    from app.services.assistant_service import _postprocess_reply

    raw = (
        "| Skill | Present? |\n"
        "| --- | --- |\n"
        "| Python | ✅ |\n"
        "| Kubernetes | ❌ |\n"
        "| Note | **Short bold** and **this is a very long bold phrase inside a single cell** |\n"
        "See 【S1】 and [ S2 ] for details."
    )
    cleaned = _postprocess_reply(raw)
    assert "| Python | Yes |" in cleaned
    assert "| Kubernetes | No |" in cleaned
    assert "[S1]" in cleaned
    assert "[S2]" in cleaned
    assert "【S1】" not in cleaned
    assert "**Short bold**" in cleaned
