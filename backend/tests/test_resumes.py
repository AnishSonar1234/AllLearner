"""Resume analyzer tests."""

from __future__ import annotations

SAMPLE_RESUME = """Jane Candidate
jane.candidate@example.com | +1 555 123 4567 | https://github.com/janecandidate

Summary
Frontend developer with experience building accessible React applications.

Skills
JavaScript, TypeScript, React, HTML/CSS, Tailwind CSS, Git, Testing

Experience
Built a dashboard used by 2,000 monthly users, reducing load time by 35%.
Led the migration to TypeScript and improved accessibility across 20 screens.
Designed and shipped a design system adopted by 4 product teams.

Education
BSc Computer Science, State University

Projects
Created an open-source component library with 300 GitHub stars.
"""


def _upload(client, headers, filename="resume.txt", content=SAMPLE_RESUME.encode(), content_type="text/plain"):
    return client.post(
        "/api/v1/resumes/analyze",
        headers=headers,
        files={"file": (filename, content, content_type)},
    )


def test_analyze_resume_and_read_history(client, headers):
    response = _upload(client, headers)
    assert response.status_code == 200
    body = response.json()
    assert body["persisted"] is True
    assert body["has_file"] is True
    assert body["id"]
    assert 0 <= body["analysis"]["ats_score"] <= 100
    assert body["analysis"]["ats_score"] > 40
    assert "React" in body["analysis"]["skills"]["detected"]
    assert body["analysis"]["stats"]["has_email"] is True
    assert body["analysis"]["sections"]
    assert body["analysis"]["suggestions"]

    history = client.get("/api/v1/resumes/history", headers=headers)
    assert history.status_code == 200
    payload = history.json()
    assert payload["total"] >= 1
    assert payload["items"][0]["filename"] == "resume.txt"
    assert payload["items"][0]["has_file"] is True

    detail = client.get(f"/api/v1/resumes/{body['id']}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["ats_score"] == body["analysis"]["ats_score"]
    assert detail.json()["has_file"] is True

    download = client.get(f"/api/v1/resumes/{body['id']}/download", headers=headers)
    assert download.status_code == 200
    assert download.content == SAMPLE_RESUME.encode()
    assert 'attachment; filename="resume.txt"' in download.headers["content-disposition"]

    deleted = client.delete(f"/api/v1/resumes/{body['id']}", headers=headers)
    assert deleted.status_code == 204

    after_delete = client.get(f"/api/v1/resumes/{body['id']}/download", headers=headers)
    assert after_delete.status_code == 404


def test_rejects_unsupported_file_type(client, headers):
    response = _upload(client, headers, filename="resume.exe", content=b"binary")
    assert response.status_code == 415


def test_rejects_empty_file(client, headers):
    response = _upload(client, headers, content=b"")
    assert response.status_code == 400


def test_rejects_oversized_file(client, headers):
    oversized = b"a" * (1024 * 1024 + 10)
    response = _upload(client, headers, content=oversized)
    assert response.status_code == 413


def test_resume_history_is_scoped_to_user(client):
    from tests.conftest import auth_headers

    first = auth_headers()
    _upload(client, first)
    second = auth_headers()
    response = client.get("/api/v1/resumes/history", headers=second)
    assert response.status_code == 200
    assert response.json()["total"] == 0
