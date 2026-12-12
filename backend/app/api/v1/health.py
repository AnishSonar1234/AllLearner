"""Health and readiness endpoints."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter

from app.core.config import get_settings
from app.core.metrics import metrics
from app.db.session import check_database
from app.schemas.common import HealthComponent, HealthResponse, LivenessResponse

router = APIRouter(tags=["health"])


async def build_health_response() -> HealthResponse:
    settings = get_settings()
    database = await check_database()
    auth_configured = settings.auth_configured

    db_status = str(database["status"])
    overall = "ok" if db_status == "connected" and auth_configured else "degraded"

    return HealthResponse(
        status=overall,
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        timestamp=datetime.now(UTC),
        components={
            "database": HealthComponent(
                status=db_status,
                message=str(database["message"]),
                configured=bool(database["configured"]),
            ),
            "authentication": HealthComponent(
                status="configured" if auth_configured else "not_configured",
                message=(
                    "Email/password accounts with signed API tokens"
                    if auth_configured
                    else "Set DATABASE_URL to enable accounts"
                ),
                configured=auth_configured,
            ),
            "ai_assistant": HealthComponent(
                status="ai" if settings.groq_configured else "guided",
                message=(
                    "Groq provider configured"
                    if settings.groq_configured
                    else "Using the built-in guided career advisor"
                ),
                configured=settings.groq_configured,
            ),
        },
    )


@router.get("/health", response_model=HealthResponse, summary="Service health check")
async def health() -> HealthResponse:
    return await build_health_response()


@router.get("/health/live", response_model=LivenessResponse, summary="Liveness probe")
async def liveness() -> LivenessResponse:
    return LivenessResponse(timestamp=datetime.now(UTC))


@router.get("/health/metrics", summary="Runtime metrics summary")
async def health_metrics() -> dict:
    return metrics.snapshot()
