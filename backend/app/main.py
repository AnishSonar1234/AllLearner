"""AI Career Compass FastAPI application factory."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse

from app.api.v1 import router as v1_router
from app.api.v1.health import build_health_response
from app.core.config import get_settings
from app.core.logging import RequestContextMiddleware, configure_logging
from app.core.metrics import metrics
from app.core.rate_limit import RateLimitMiddleware
from app.db.session import DatabaseUnavailableError, dispose_db, init_db
from app.schemas.common import HealthResponse, LivenessResponse

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    configure_logging(settings)
    if settings.environment.lower() == "production" and not settings.jwt_secret:
        raise RuntimeError("JWT_SECRET must be set when ENVIRONMENT=production")
    logger.info(
        "Starting %s v%s (env=%s, db=%s, auth=%s)",
        settings.app_name,
        settings.app_version,
        settings.environment,
        "configured" if settings.database_configured else "not_configured",
        "configured" if settings.auth_configured else "not_configured",
    )
    await init_db()
    try:
        yield
    finally:
        await dispose_db()
        logger.info("Shutdown complete")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Backend for AI Career Compass: resume analysis, job matching, skill gaps, "
            "learning roadmaps, calendar planning and progress analytics."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID", "X-Process-Time-Ms"],
    )
    app.add_middleware(GZipMiddleware, minimum_size=1000)
    app.add_middleware(RateLimitMiddleware, settings=settings)
    app.add_middleware(RequestContextMiddleware)

    @app.exception_handler(DatabaseUnavailableError)
    async def database_unavailable_handler(
        _: Request, exc: DatabaseUnavailableError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "detail": (
                    "The database is not configured. Set DATABASE_URL and apply the "
                    "Alembic migrations to enable this feature."
                ),
                "code": "database_unavailable",
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        logger.exception(
            "Unhandled exception on %s %s (request_id=%s)",
            request.method,
            request.url.path,
            request_id,
            exc_info=exc,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "detail": "Internal server error.",
                "code": "internal_error",
                "request_id": request_id,
            },
        )

    @app.get("/", tags=["meta"], summary="API information")
    async def root() -> dict:
        return {
            "name": settings.app_name,
            "version": settings.app_version,
            "environment": settings.environment,
            "docs": "/docs",
            "health": "/health",
            "metrics": "/metrics",
            "api": settings.api_v1_prefix,
        }

    @app.get("/health", response_model=HealthResponse, tags=["health"], summary="Health check")
    async def health() -> HealthResponse:
        return await build_health_response()

    @app.get(
        "/health/live",
        response_model=LivenessResponse,
        tags=["health"],
        summary="Liveness probe",
    )
    async def liveness() -> LivenessResponse:
        return LivenessResponse(timestamp=datetime.now(UTC))

    @app.get(
        "/health/ready",
        response_model=HealthResponse,
        tags=["health"],
        summary="Readiness probe (checks database connectivity)",
    )
    async def readiness() -> JSONResponse:
        payload = await build_health_response()
        code = (
            status.HTTP_200_OK
            if payload.status == "ok"
            else status.HTTP_503_SERVICE_UNAVAILABLE
        )
        return JSONResponse(status_code=code, content=payload.model_dump(mode="json"))

    @app.get("/metrics", tags=["health"], summary="Prometheus metrics")
    async def prometheus_metrics() -> Response:
        return PlainTextResponse(
            metrics.render_prometheus(),
            media_type="text/plain; version=0.0.4; charset=utf-8",
        )

    app.include_router(v1_router.api_router, prefix=settings.api_v1_prefix)
    return app


app = create_app()
