"""Async database engine, session dependency and health checks."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import Settings, get_settings
from app.db import models  # noqa: F401 - ensure models are registered
from app.db.base import Base

logger = logging.getLogger(__name__)


class DatabaseUnavailableError(RuntimeError):
    """Raised when a database-backed endpoint is called without a database."""


_engine: AsyncEngine | None = None
_sessionmaker: async_sessionmaker[AsyncSession] | None = None


def get_engine() -> AsyncEngine | None:
    global _engine
    settings = get_settings()
    if _engine is None and settings.database_url:
        url = settings.database_url
        engine_kwargs: dict = {
            "echo": settings.debug,
            "pool_pre_ping": True,
            "future": True,
        }
        if not url.startswith("sqlite"):
            engine_kwargs.update(
                {
                    "pool_recycle": max(60, settings.db_pool_recycle_seconds),
                    "pool_size": max(1, settings.db_pool_size),
                    "max_overflow": max(0, settings.db_max_overflow),
                    "pool_timeout": max(5, settings.db_pool_timeout_seconds),
                }
            )
            if url.startswith("postgresql+asyncpg://"):
                engine_kwargs["connect_args"] = {
                    "statement_cache_size": max(0, settings.db_statement_cache_size),
                }
        _engine = create_async_engine(url, **engine_kwargs)
    return _engine


def get_sessionmaker() -> async_sessionmaker[AsyncSession] | None:
    global _sessionmaker
    engine = get_engine()
    if _sessionmaker is None and engine is not None:
        _sessionmaker = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    return _sessionmaker


async def get_session() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency for required database access."""
    maker = get_sessionmaker()
    if maker is None:
        raise DatabaseUnavailableError("Database is not configured")
    async with maker() as session:
        yield session


async def get_optional_session() -> AsyncIterator[AsyncSession | None]:
    """Dependency for endpoints that can work without a database."""
    maker = get_sessionmaker()
    if maker is None:
        yield None
        return
    async with maker() as session:
        yield session


async def init_db() -> None:
    """Create tables for local development/tests when explicitly enabled."""
    settings = get_settings()
    if not settings.auto_create_tables:
        return
    engine = get_engine()
    if engine is None:
        logger.warning("AUTO_CREATE_TABLES is enabled but DATABASE_URL is not set")
        return
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables ensured (auto_create_tables=true)")


async def check_database() -> dict[str, str | bool]:
    """Return a structured connectivity status without raising."""
    settings: Settings = get_settings()
    if not settings.database_url:
        return {
            "configured": False,
            "status": "not_configured",
            "message": "DATABASE_URL is not set",
        }

    engine = get_engine()
    if engine is None:
        return {"configured": True, "status": "error", "message": "Engine initialisation failed"}

    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return {"configured": True, "status": "connected", "message": "Database reachable"}
    except (SQLAlchemyError, OSError) as exc:
        logger.warning("Database health check failed: %s", exc)
        return {"configured": True, "status": "error", "message": "Database unreachable"}


async def dispose_db() -> None:
    global _engine, _sessionmaker
    if _engine is not None:
        await _engine.dispose()
    _engine = None
    _sessionmaker = None
