"""Alembic environment for the async SQLAlchemy engine.

The migration URL comes from ``ALEMBIC_DATABASE_URL`` when set, otherwise from
the application ``DATABASE_URL`` setting. Applying migrations with a direct
(non-pooled) Neon URL is recommended.
"""

from __future__ import annotations

import asyncio
import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import Settings, get_settings
from app.db import models  # noqa: F401 - register tables on the metadata
from app.db.base import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)


def _resolve_url() -> str:
    raw = os.getenv("ALEMBIC_DATABASE_URL") or get_settings().database_url
    if not raw:
        raise RuntimeError(
            "No database URL configured. Set ALEMBIC_DATABASE_URL or DATABASE_URL."
        )
    # Reuse the app's normalisation (postgres:// -> postgresql+asyncpg://,
    # sslmode -> ssl, strip pooler-only query parameters).
    normaliser = Settings(database_url=raw)
    return normaliser.database_url or raw


database_url = _resolve_url()
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Render SQL to stdout without connecting to a database."""
    context.configure(
        url=database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        compare_server_default=True,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    connectable = create_async_engine(database_url, poolclass=pool.NullPool)
    try:
        async with connectable.connect() as connection:
            await connection.run_sync(do_run_migrations)
    finally:
        await connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
