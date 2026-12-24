"""Application settings loaded from environment variables."""

from __future__ import annotations

import secrets
from functools import lru_cache
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Development fallback so the API can start without configuration. Production
# deployments must provide JWT_SECRET; tokens signed with this key do not
# survive a process restart.
_EPHEMERAL_JWT_SECRET = secrets.token_urlsafe(48)


class Settings(BaseSettings):
    """Central, typed application configuration.

    Values come from environment variables or a local `.env` file. Secrets are
    never hardcoded and every optional integration degrades gracefully.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "AI Career Compass API"
    app_version: str = "0.1.0"
    environment: str = "development"
    debug: bool = False
    log_level: str = "INFO"
    api_v1_prefix: str = "/api/v1"

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    frontend_url: str = "http://localhost:5173"

    # Authentication: email/password accounts stored in PostgreSQL, with
    # short-lived bearer tokens signed by this API.
    jwt_secret: str | None = None
    jwt_algorithm: str = "HS256"
    jwt_issuer: str = "ai-career-compass"
    jwt_audience: str = "ai-career-compass"
    access_token_expire_minutes: int = 60 * 24 * 7
    password_reset_expire_minutes: int = 30
    # Development convenience: return the reset token in the API response when
    # no SMTP server is configured. Never enable this in production.
    expose_password_reset_token: bool = False

    # Optional SMTP delivery for password reset messages. When unset, reset
    # links are logged (development) or silently discarded (production).
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_from: str | None = None
    smtp_use_tls: bool = True
    smtp_use_ssl: bool = False

    # Database & Neon connection pooling
    database_url: str | None = None
    auto_create_tables: bool = False
    db_pool_size: int = 5
    db_max_overflow: int = 5
    db_pool_recycle_seconds: int = 1800
    db_pool_timeout_seconds: int = 30
    # Disable asyncpg prepared-statement cache when using Neon/PgBouncer transaction pooling.
    db_statement_cache_size: int = 0

    # Production logging & rate limiting
    log_json: bool = False
    rate_limit_enabled: bool = True
    rate_limit_general_per_minute: int = 180
    rate_limit_auth_per_minute: int = 30
    rate_limit_ai_per_minute: int = 25
    rate_limit_upload_per_minute: int = 15

    # AI assistant & job analysis (optional, Groq OpenAI-compatible API)
    groq_api_key: str | None = None
    groq_model: str = "openai/gpt-oss-120b"
    groq_base_url: str = "https://api.groq.com/openai/v1"
    groq_timeout_seconds: float = 25.0
    groq_max_retries: int = 2

    # Separately configurable RAG embeddings & vector store (Groq does not provide a vector DB)
    embedding_provider: str = "auto"  # auto | openai | ollama | local
    embedding_api_key: str | None = None
    embedding_base_url: str | None = None
    embedding_model: str = "text-embedding-3-small"
    embedding_dimensions: int = 256
    embedding_timeout_seconds: float = 20.0
    vector_store_backend: str = "auto"  # auto | pgvector | json_sql
    rag_top_k: int = 6
    rag_chunk_size: int = 750
    rag_chunk_overlap: int = 120
    rag_min_score: float = 0.05

    # Provider-independent job feeds (approved public APIs; curated roles always available)
    live_jobs_feed_url: str | None = "https://remotive.com/api/remote-jobs"
    arbeitnow_feed_url: str | None = "https://www.arbeitnow.com/api/job-board-api"
    external_jobs_feed_url: str | None = None
    adzuna_app_id: str | None = None
    adzuna_app_key: str | None = None
    adzuna_country: str = "us"
    live_jobs_cache_seconds: int = 600

    max_resume_size_mb: int = 5

    @field_validator(
        "jwt_secret",
        "smtp_host",
        "smtp_username",
        "smtp_password",
        "smtp_from",
        "database_url",
        "groq_api_key",
        "embedding_api_key",
        "embedding_base_url",
        "live_jobs_feed_url",
        "arbeitnow_feed_url",
        "external_jobs_feed_url",
        "adzuna_app_id",
        "adzuna_app_key",
        mode="before",
    )
    @classmethod
    def _blank_to_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("database_url")
    @classmethod
    def _normalize_database_url(cls, value: str | None) -> str | None:
        """Convert common Postgres/Neon URLs into an asyncpg URL."""
        if not value:
            return None

        if value.startswith("postgres://"):
            value = "postgresql+asyncpg://" + value[len("postgres://") :]
        elif value.startswith("postgresql://"):
            value = "postgresql+asyncpg://" + value[len("postgresql://") :]

        if not value.startswith("postgresql+asyncpg://"):
            return value

        parts = urlsplit(value)
        query = []
        for key, val in parse_qsl(parts.query, keep_blank_values=True):
            if key == "sslmode":
                # asyncpg uses `ssl` rather than libpq's `sslmode`.
                if val in {"require", "verify-ca", "verify-full"}:
                    query.append(("ssl", val))
                continue
            if key in {"channel_binding", "pgbouncer", "connection_limit", "schema"}:
                # Neon/PgBouncer pooler hints that asyncpg does not accept.
                # asyncpg negotiates SCRAM itself.
                continue
            query.append((key, val))

        return urlunsplit(
            (parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment)
        )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def jwt_signing_key(self) -> str:
        """Key used to sign and verify access tokens."""
        return self.jwt_secret or _EPHEMERAL_JWT_SECRET

    @property
    def database_configured(self) -> bool:
        return bool(self.database_url)

    @property
    def auth_configured(self) -> bool:
        """Email/password authentication requires the application database."""
        return self.database_configured and bool(self.jwt_signing_key)

    @property
    def smtp_configured(self) -> bool:
        return bool(self.smtp_host)

    @property
    def password_reset_token_visible(self) -> bool:
        return self.expose_password_reset_token or self.environment.lower() in {
            "development",
            "local",
            "test",
        }

    @property
    def groq_configured(self) -> bool:
        return bool(self.groq_api_key)

    @property
    def embedding_external_configured(self) -> bool:
        provider = self.embedding_provider.strip().lower()
        if provider == "ollama":
            return bool(self.embedding_base_url)
        if provider in {"openai", "auto"}:
            return bool(self.embedding_api_key)
        return False


@lru_cache
def get_settings() -> Settings:
    return Settings()
