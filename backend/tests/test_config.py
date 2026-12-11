"""Settings and connection-string normalisation tests."""

from __future__ import annotations

from app.core.config import Settings

NEON_POOLED_URL = (
    "postgresql://neondb_owner:secret@"
    "ep-cool-darkness-123456-pooler.us-east-2.aws.neon.tech/neondb"
    "?sslmode=require&channel_binding=require"
)


def test_neon_url_is_normalised_for_asyncpg():
    settings = Settings(database_url=NEON_POOLED_URL)

    assert settings.database_url == (
        "postgresql+asyncpg://neondb_owner:secret@"
        "ep-cool-darkness-123456-pooler.us-east-2.aws.neon.tech/neondb"
        "?ssl=require"
    )
    assert settings.database_configured is True


def test_blank_database_url_and_groq_key_are_treated_as_unset():
    settings = Settings(database_url="   ", groq_api_key="")

    assert settings.database_url is None
    assert settings.database_configured is False
    assert settings.groq_api_key is None
    assert settings.groq_configured is False
