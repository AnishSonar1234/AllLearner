"""In-process sliding-window API rate limiter middleware."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from collections.abc import Awaitable, Callable

from fastapi import Request, Response, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import Settings

_SKIP_PATHS = {"/", "/health", "/health/live", "/health/ready", "/metrics", "/docs", "/redoc", "/openapi.json"}


class SlidingWindowRateLimiter:
    """Thread-safe sliding-window counter keyed by ``(bucket, client_ip)``."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._events: dict[tuple[str, str], deque[float]] = defaultdict(deque)

    def reset(self) -> None:
        with self._lock:
            self._events.clear()

    def check(
        self, bucket: str, client_ip: str, limit: int, window_seconds: int = 60
    ) -> tuple[bool, int, int]:
        """Return ``(allowed, remaining, retry_after_seconds)``."""
        now = time.monotonic()
        cutoff = now - window_seconds
        key = (bucket, client_ip)

        with self._lock:
            dq = self._events[key]
            while dq and dq[0] <= cutoff:
                dq.popleft()
            if len(dq) >= limit:
                retry_after = max(1, int(window_seconds - (now - dq[0])) + 1)
                return False, 0, retry_after
            dq.append(now)
            remaining = max(0, limit - len(dq))
            return True, remaining, 0


rate_limiter = SlidingWindowRateLimiter()


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        first = forwarded.split(",")[0].strip()
        if first:
            return first
    return request.client.host if request.client else "unknown"


def _classify_bucket(path: str, settings: Settings) -> tuple[str, int]:
    if path.startswith(f"{settings.api_v1_prefix}/auth/"):
        return "auth", settings.rate_limit_auth_per_minute
    if (
        path.startswith(f"{settings.api_v1_prefix}/assistant/")
        or path.startswith(f"{settings.api_v1_prefix}/calendar/timetable/")
        or path.startswith(f"{settings.api_v1_prefix}/planner/roadmaps/generate")
    ):
        return "ai", settings.rate_limit_ai_per_minute
    if path.startswith(f"{settings.api_v1_prefix}/resumes/analyze"):
        return "upload", settings.rate_limit_upload_per_minute
    return "general", settings.rate_limit_general_per_minute


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Apply tiered per-IP rate limits with standard ``Retry-After`` headers."""

    def __init__(self, app, settings: Settings) -> None:
        super().__init__(app)
        self.settings = settings

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if (
            not self.settings.rate_limit_enabled
            or request.method == "OPTIONS"
            or request.url.path in _SKIP_PATHS
            or request.url.path.startswith(f"{self.settings.api_v1_prefix}/health")
        ):
            return await call_next(request)

        bucket, limit = _classify_bucket(request.url.path, self.settings)
        if limit <= 0:
            return await call_next(request)

        ip = _client_ip(request)
        allowed, remaining, retry_after = rate_limiter.check(bucket, ip, limit, window_seconds=60)
        if not allowed:
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={
                    "detail": f"Rate limit exceeded for {bucket} endpoints. Try again in {retry_after}s.",
                    "code": "rate_limit_exceeded",
                    "retry_after_seconds": retry_after,
                },
                headers={
                    "Retry-After": str(retry_after),
                    "X-RateLimit-Limit": str(limit),
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Bucket": bucket,
                },
            )

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(limit)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        response.headers["X-RateLimit-Bucket"] = bucket
        return response
