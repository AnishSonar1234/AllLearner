"""Health, metadata and connectivity tests."""

from __future__ import annotations


def test_root_metadata(client):
    response = client.get("/")
    assert response.status_code == 200
    body = response.json()
    assert body["name"]
    assert body["api"] == "/api/v1"


def test_health_reports_database_and_auth(client):
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["components"]["database"]["status"] == "connected"
    assert body["components"]["database"]["configured"] is True
    assert body["components"]["authentication"]["status"] == "configured"
    assert body["components"]["ai_assistant"]["status"] == "guided"
    assert response.headers["x-request-id"]


def test_versioned_health_and_liveness(client):
    health = client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["service"]

    live = client.get("/api/v1/health/live")
    assert live.status_code == 200
    assert live.json()["status"] == "ok"


def test_protected_endpoint_requires_auth(client):
    response = client.get("/api/v1/profiles/me")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_metrics_endpoints_report_requests(client):
    client.get("/health/live")
    prom = client.get("/metrics")
    assert prom.status_code == 200
    assert "text/plain" in prom.headers["content-type"]
    assert "http_requests_total" in prom.text
    assert "process_uptime_seconds" in prom.text

    summary = client.get("/api/v1/health/metrics")
    assert summary.status_code == 200
    body = summary.json()
    assert body["total_requests"] >= 2
    assert "requests_by_status_class" in body
