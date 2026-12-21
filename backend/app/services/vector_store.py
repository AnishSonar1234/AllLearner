"""Vector store abstraction supporting Neon pgvector and SQLAlchemy JSON fallback."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.models import RagDocumentChunk
from app.services.embedding_service import cosine_similarity, format_pgvector_literal

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class ChunkToStore:
    source_type: str
    source_id: str
    source_label: str
    chunk_index: int
    content: str
    content_hash: str
    metadata: dict[str, Any] = field(default_factory=dict)
    embedding: list[float] = field(default_factory=list)
    embedding_provider: str = "local"
    embedding_model: str = ""


@dataclass(slots=True)
class VectorSearchHit:
    id: str
    source_type: str
    source_id: str
    source_label: str
    chunk_index: int
    content: str
    score: float
    metadata: dict[str, Any] = field(default_factory=dict)


class VectorStore(ABC):
    """Storage-agnostic interface for user-scoped semantic vector retrieval."""

    backend_name: str

    @abstractmethod
    async def upsert_chunks(
        self,
        user_id: UUID,
        chunks: list[ChunkToStore],
        *,
        replace_user_index: bool = True,
    ) -> int:
        """Persist document chunks and embeddings strictly scoped to ``user_id``."""

    @abstractmethod
    async def search(
        self,
        user_id: UUID,
        query_embedding: list[float],
        *,
        top_k: int = 6,
        min_score: float = 0.05,
        source_types: list[str] | None = None,
    ) -> list[VectorSearchHit]:
        """Return top-K semantically similar chunks owned by ``user_id``."""

    @abstractmethod
    async def get_user_chunk_hashes(self, user_id: UUID) -> dict[tuple[str, str, int], str]:
        """Return existing `(source_type, source_id, chunk_index) -> content_hash`."""

    @abstractmethod
    async def count_user_chunks(self, user_id: UUID) -> int:
        """Return the total number of indexed chunks for ``user_id``."""

    @abstractmethod
    async def delete_user_chunks(self, user_id: UUID) -> int:
        """Delete all indexed chunks belonging to ``user_id``."""


class SqlAlchemyJsonVectorStore(VectorStore):
    """Fallback vector store persisted in the same primary database (Neon JSONB or SQLite).

    Avoids introducing any second primary database when pgvector is unavailable.
    """

    backend_name = "json_sql"

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_user_chunk_hashes(self, user_id: UUID) -> dict[tuple[str, str, int], str]:
        rows = (
            await self.session.execute(
                select(
                    RagDocumentChunk.source_type,
                    RagDocumentChunk.source_id,
                    RagDocumentChunk.chunk_index,
                    RagDocumentChunk.content_hash,
                ).where(RagDocumentChunk.user_id == user_id)
            )
        ).all()
        return {(r[0], r[1], r[2]): r[3] for r in rows}

    async def count_user_chunks(self, user_id: UUID) -> int:
        rows = (
            await self.session.execute(
                select(RagDocumentChunk.id).where(RagDocumentChunk.user_id == user_id)
            )
        ).all()
        return len(rows)

    async def delete_user_chunks(self, user_id: UUID) -> int:
        result = await self.session.execute(
            delete(RagDocumentChunk).where(RagDocumentChunk.user_id == user_id)
        )
        await self.session.commit()
        return int(result.rowcount or 0)

    async def upsert_chunks(
        self,
        user_id: UUID,
        chunks: list[ChunkToStore],
        *,
        replace_user_index: bool = True,
    ) -> int:
        existing_rows = (
            await self.session.execute(
                select(RagDocumentChunk).where(RagDocumentChunk.user_id == user_id)
            )
        ).scalars().all()
        existing_map = {
            (row.source_type, row.source_id, row.chunk_index): row
            for row in existing_rows
        }
        incoming_keys: set[tuple[str, str, int]] = set()
        written = 0

        for chunk in chunks:
            key = (chunk.source_type, chunk.source_id, chunk.chunk_index)
            incoming_keys.add(key)
            existing = existing_map.get(key)
            dim = len(chunk.embedding)
            if existing is not None:
                existing.source_label = chunk.source_label
                existing.content = chunk.content
                existing.content_hash = chunk.content_hash
                existing.metadata_json = chunk.metadata
                existing.embedding_provider = chunk.embedding_provider
                existing.embedding_model = chunk.embedding_model
                existing.embedding_dim = dim
                existing.embedding_json = chunk.embedding
            else:
                self.session.add(
                    RagDocumentChunk(
                        user_id=user_id,
                        source_type=chunk.source_type,
                        source_id=chunk.source_id,
                        source_label=chunk.source_label,
                        chunk_index=chunk.chunk_index,
                        content=chunk.content,
                        content_hash=chunk.content_hash,
                        metadata_json=chunk.metadata,
                        embedding_provider=chunk.embedding_provider,
                        embedding_model=chunk.embedding_model,
                        embedding_dim=dim,
                        embedding_json=chunk.embedding,
                    )
                )
            written += 1

        if replace_user_index:
            for key, row in existing_map.items():
                if key not in incoming_keys:
                    await self.session.delete(row)

        await self.session.commit()
        return written

    async def search(
        self,
        user_id: UUID,
        query_embedding: list[float],
        *,
        top_k: int = 6,
        min_score: float = 0.05,
        source_types: list[str] | None = None,
    ) -> list[VectorSearchHit]:
        stmt = select(RagDocumentChunk).where(RagDocumentChunk.user_id == user_id)
        if source_types:
            stmt = stmt.where(RagDocumentChunk.source_type.in_(source_types))
        rows = (await self.session.execute(stmt)).scalars().all()

        scored: list[VectorSearchHit] = []
        for row in rows:
            vec = row.embedding_json or []
            if not isinstance(vec, list) or len(vec) != len(query_embedding):
                continue
            sim = cosine_similarity(query_embedding, [float(v) for v in vec])
            if sim >= min_score:
                scored.append(
                    VectorSearchHit(
                        id=str(row.id),
                        source_type=row.source_type,
                        source_id=row.source_id,
                        source_label=row.source_label,
                        chunk_index=row.chunk_index,
                        content=row.content,
                        score=round(float(sim), 4),
                        metadata=dict(row.metadata_json or {}),
                    )
                )

        scored.sort(key=lambda hit: hit.score, reverse=True)
        return scored[: max(1, top_k)]


class PgVectorStore(SqlAlchemyJsonVectorStore):
    """Neon PostgreSQL pgvector store using cosine distance (`<=>`).

    Inherits CRUD helpers from `SqlAlchemyJsonVectorStore`, keeping `embedding_json`
    populated alongside the native `embedding vector(256)` column so downgrades or
    dimension migrations remain lossless.
    """

    backend_name = "pgvector"

    def __init__(self, session: AsyncSession, *, column_dim: int = 256) -> None:
        super().__init__(session)
        self.column_dim = column_dim

    async def upsert_chunks(
        self,
        user_id: UUID,
        chunks: list[ChunkToStore],
        *,
        replace_user_index: bool = True,
    ) -> int:
        written = await super().upsert_chunks(
            user_id, chunks, replace_user_index=replace_user_index
        )
        # Populate native pgvector column when embedding dimensions match schema.
        for chunk in chunks:
            if len(chunk.embedding) != self.column_dim:
                continue
            literal = format_pgvector_literal(chunk.embedding)
            await self.session.execute(
                text(
                    "UPDATE public.rag_document_chunks "
                    "SET embedding = CAST(:vec AS vector) "
                    "WHERE user_id = :user_id "
                    "  AND source_type = :source_type "
                    "  AND source_id = :source_id "
                    "  AND chunk_index = :chunk_index"
                ),
                {
                    "vec": literal,
                    "user_id": user_id,
                    "source_type": chunk.source_type,
                    "source_id": chunk.source_id,
                    "chunk_index": chunk.chunk_index,
                },
            )
        await self.session.commit()
        return written

    async def search(
        self,
        user_id: UUID,
        query_embedding: list[float],
        *,
        top_k: int = 6,
        min_score: float = 0.05,
        source_types: list[str] | None = None,
    ) -> list[VectorSearchHit]:
        if len(query_embedding) != self.column_dim:
            return await super().search(
                user_id,
                query_embedding,
                top_k=top_k,
                min_score=min_score,
                source_types=source_types,
            )

        literal = format_pgvector_literal(query_embedding)
        params: dict[str, Any] = {
            "vec": literal,
            "user_id": user_id,
            "limit": max(1, top_k),
        }
        type_clause = ""
        if source_types:
            type_clause = " AND source_type = ANY(:source_types)"
            params["source_types"] = list(source_types)

        sql = text(
            "SELECT id, source_type, source_id, source_label, chunk_index, content, "
            "       metadata_json, (1 - (embedding <=> CAST(:vec AS vector))) AS score "
            "FROM public.rag_document_chunks "
            "WHERE user_id = :user_id AND embedding IS NOT NULL"
            f"{type_clause} "
            "ORDER BY embedding <=> CAST(:vec AS vector) ASC "
            "LIMIT :limit"
        )
        rows = (await self.session.execute(sql, params)).mappings().all()
        hits: list[VectorSearchHit] = []
        for row in rows:
            score = float(row.get("score") or 0.0)
            if score < min_score:
                continue
            hits.append(
                VectorSearchHit(
                    id=str(row["id"]),
                    source_type=str(row["source_type"]),
                    source_id=str(row["source_id"]),
                    source_label=str(row["source_label"] or ""),
                    chunk_index=int(row["chunk_index"]),
                    content=str(row["content"]),
                    score=round(score, 4),
                    metadata=dict(row.get("metadata_json") or {}),
                )
            )
        return hits


async def detect_pgvector_support(session: AsyncSession) -> bool:
    """Return True if PostgreSQL has pgvector extension and `embedding` column ready."""
    bind = session.get_bind()
    dialect_name = bind.dialect.name if bind is not None else ""
    if dialect_name != "postgresql":
        return False

    try:
        ext = await session.execute(
            text("SELECT 1 FROM pg_extension WHERE extname = 'vector' LIMIT 1")
        )
        if ext.scalar_one_or_none() is None:
            return False
        col = await session.execute(
            text(
                "SELECT 1 FROM information_schema.columns "
                "WHERE table_schema = 'public' "
                "  AND table_name = 'rag_document_chunks' "
                "  AND column_name = 'embedding' "
                "LIMIT 1"
            )
        )
        return col.scalar_one_or_none() is not None
    except Exception:  # noqa: BLE001
        logger.debug("pgvector capability probe failed; falling back to json_sql", exc_info=True)
        return False


async def get_vector_store(session: AsyncSession, settings: Settings) -> VectorStore:
    """Select the vector store backend without changing the primary database."""
    preference = (settings.vector_store_backend or "auto").strip().lower()
    if preference == "json_sql":
        return SqlAlchemyJsonVectorStore(session)
    if preference == "pgvector":
        if await detect_pgvector_support(session):
            return PgVectorStore(session, column_dim=256)
        logger.warning("VECTOR_STORE_BACKEND=pgvector requested, but pgvector is unavailable; using json_sql fallback")
        return SqlAlchemyJsonVectorStore(session)

    # auto mode
    if await detect_pgvector_support(session):
        return PgVectorStore(session, column_dim=256)
    return SqlAlchemyJsonVectorStore(session)
