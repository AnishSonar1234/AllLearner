"""Configurable embedding providers for RAG (independent of Groq LLM inference)."""

from __future__ import annotations

import hashlib
import logging
import math
import re
from abc import ABC, abstractmethod
from collections import Counter
from collections.abc import Callable
from typing import Any

import httpx

from app.core.config import Settings

logger = logging.getLogger(__name__)

_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9+#.\-/]{0,}")

_STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "for", "from",
    "has", "have", "how", "i", "in", "is", "it", "me", "my", "of", "on", "or",
    "should", "that", "the", "this", "to", "was", "were", "what", "which", "who",
    "why", "will", "with", "you", "your", "am", "into", "about", "our", "their",
    "them", "then", "than", "also", "been", "very", "just", "some", "any", "more",
}

_CONCEPT_EXPANSIONS: dict[str, tuple[str, ...]] = {
    "ats": ("resume", "score", "applicant", "tracking", "keyword", "section"),
    "score": ("ats", "rating", "grade", "breakdown", "match"),
    "missing": ("gap", "lacking", "needed", "absent", "unmatched"),
    "gap": ("missing", "lacking", "weakness", "priority", "skill"),
    "skill": ("skills", "technical", "competency", "stack", "tool"),
    "roadmap": ("learning", "plan", "schedule", "week", "study", "milestone", "stage"),
    "schedule": ("roadmap", "plan", "study", "week", "timeline", "calendar"),
    "study": ("roadmap", "learn", "schedule", "practice", "course", "plan"),
    "job": ("role", "position", "opening", "listing", "company", "apply"),
    "apply": ("application", "job", "status", "tracker", "submit", "interview"),
    "application": ("apply", "tracker", "status", "interviewing", "applied", "selected"),
    "saved": ("bookmark", "shortlist", "favorite", "job"),
    "project": ("portfolio", "built", "developed", "github", "implementation"),
    "interview": ("question", "behavioral", "technical", "star", "round", "prep"),
    "resume": ("cv", "ats", "experience", "summary", "education", "section"),
    "compare": ("comparison", "match", "alignment", "difference", "vs"),
    "improve": ("rewrite", "strengthen", "optimize", "enhance", "fix", "better"),
    "experience": ("work", "employment", "career", "years", "role"),
    "education": ("degree", "university", "bachelor", "master", "coursework"),
    "recommendation": ("match", "recommended", "score", "best", "top", "job"),
}


class EmbeddingError(RuntimeError):
    """Raised when an embedding provider fails to generate vectors."""


def _stem(token: str) -> str:
    if len(token) <= 3:
        return token
    for suffix, min_len in (
        ("ations", 8),
        ("ation", 7),
        ("ments", 7),
        ("ment", 6),
        ("ing", 5),
        ("ies", 5),
        ("ied", 5),
        ("ers", 5),
        ("ed", 4),
        ("es", 4),
        ("s", 4),
    ):
        if token.endswith(suffix) and len(token) >= min_len:
            if suffix in {"ies", "ied"}:
                return token[: -len(suffix)] + "y"
            return token[: -len(suffix)]
    return token


def _tokenize_with_features(text: str) -> list[tuple[str, float]]:
    lowered = text.lower()
    raw_tokens = [tok for tok in _TOKEN_RE.findall(lowered) if tok not in _STOP_WORDS]
    if not raw_tokens:
        return []

    features: list[tuple[str, float]] = []
    stemmed: list[str] = []
    for tok in raw_tokens:
        base = _stem(tok)
        stemmed.append(base)
        features.append((f"w:{base}", 1.0))
        if base != tok:
            features.append((f"r:{tok}", 0.5))
        # Concept bridge tokens improve recall for career-domain queries.
        for expanded in _CONCEPT_EXPANSIONS.get(base, ()):
            features.append((f"c:{expanded}", 0.35))
        # Character 4-grams capture partial spelling / tech variant similarity.
        if len(base) >= 5:
            for idx in range(0, len(base) - 3):
                features.append((f"g:{base[idx:idx+4]}", 0.2))

    # Word bigrams capture phrases like "ats score", "missing skills", "study schedule".
    for idx in range(len(stemmed) - 1):
        features.append((f"b:{stemmed[idx]}_{stemmed[idx+1]}", 0.8))

    return features


def _l2_normalize(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in vec))
    if norm <= 1e-12:
        return vec
    return [round(v / norm, 6) for v in vec]


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """Compute cosine similarity between two equal-length vectors."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = 0.0
    norm_a = 0.0
    norm_b = 0.0
    for a, b in zip(vec_a, vec_b, strict=False):
        dot += a * b
        norm_a += a * a
        norm_b += b * b
    if norm_a <= 1e-12 or norm_b <= 1e-12:
        return 0.0
    return dot / (math.sqrt(norm_a) * math.sqrt(norm_b))


def format_pgvector_literal(vec: list[float]) -> str:
    """Format a float list into pgvector's `[0.1,0.2,...]` literal."""
    return "[" + ",".join(f"{float(v):.6f}" for v in vec) + "]"


class EmbeddingProvider(ABC):
    """Abstract embedding generator independent of the LLM provider."""

    provider_name: str
    model_name: str
    dimensions: int

    @abstractmethod
    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of texts into float vectors."""

    async def embed_query(self, query: str) -> list[float]:
        vectors = await self.embed_texts([query])
        return vectors[0] if vectors else [0.0] * self.dimensions


class LocalHashEmbeddingProvider(EmbeddingProvider):
    """Deterministic local dense embeddings using signed feature hashing + L2 norm.

    Requires no external API key and enables genuine cosine-similarity semantic
    retrieval offline and in SQLite/Neon fallback mode.
    """

    def __init__(self, dimensions: int = 256) -> None:
        self.provider_name = "local"
        self.model_name = f"hashed-ngram-v1-{dimensions}"
        self.dimensions = max(32, min(2048, int(dimensions)))

    def _embed_one(self, text: str) -> list[float]:
        vec = [0.0] * self.dimensions
        features = _tokenize_with_features(text)
        if not features:
            return vec

        counts: Counter[str] = Counter()
        weights: dict[str, float] = {}
        for feat, w in features:
            counts[feat] += 1
            weights[feat] = max(weights.get(feat, 0.0), w)

        for feat, tf in counts.items():
            digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
            raw_int = int.from_bytes(digest, "little")
            bucket = raw_int % self.dimensions
            sign = 1.0 if ((raw_int >> 32) & 1) == 0 else -1.0
            value = weights[feat] * (1.0 + math.log(tf))
            vec[bucket] += sign * value

        return _l2_normalize(vec)

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(text) for text in texts]


class OpenAICompatibleEmbeddingProvider(EmbeddingProvider):
    """Embedding provider for OpenAI, Ollama (`/v1/embeddings`), Voyage, Together, etc."""

    def __init__(
        self,
        *,
        provider_name: str,
        base_url: str,
        model: str,
        api_key: str | None = None,
        dimensions: int = 256,
        timeout: float = 20.0,
        client_factory: Callable[..., Any] | None = None,
    ) -> None:
        self.provider_name = provider_name
        self.model_name = model
        self.dimensions = int(dimensions)
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._timeout = max(2.0, float(timeout))
        self._client_factory = client_factory or httpx.AsyncClient

    @property
    def endpoint(self) -> str:
        return f"{self._base_url}/embeddings"

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        return headers

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []

        payload: dict[str, Any] = {
            "model": self.model_name,
            "input": texts,
        }
        if self.provider_name == "openai" and self.dimensions > 0:
            payload["dimensions"] = self.dimensions

        try:
            async with self._client_factory(timeout=self._timeout) as client:
                response = await client.post(
                    self.endpoint,
                    headers=self._headers(),
                    json=payload,
                )
                response.raise_for_status()
                body = response.json()
        except httpx.HTTPError as exc:
            raise EmbeddingError(f"Embedding provider '{self.provider_name}' request failed.") from exc
        except Exception as exc:  # noqa: BLE001
            raise EmbeddingError(f"Embedding provider '{self.provider_name}' error.") from exc

        data = body.get("data")
        if not isinstance(data, list) or len(data) != len(texts):
            raise EmbeddingError("Embedding provider returned an unexpected payload.")

        ordered = sorted(data, key=lambda item: item.get("index", 0))
        vectors: list[list[float]] = []
        for item in ordered:
            raw_vec = item.get("embedding")
            if not isinstance(raw_vec, list) or not raw_vec:
                raise EmbeddingError("Embedding provider returned an empty vector.")
            vectors.append(_l2_normalize([float(x) for x in raw_vec]))
        if vectors:
            self.dimensions = len(vectors[0])
        return vectors


def get_embedding_provider(
    settings: Settings,
    *,
    client_factory: Callable[..., Any] | None = None,
) -> EmbeddingProvider:
    """Instantiate the configured embedding provider (independent of Groq)."""
    mode = (settings.embedding_provider or "auto").strip().lower()
    dims = max(32, int(settings.embedding_dimensions or 256))

    if mode == "local":
        return LocalHashEmbeddingProvider(dimensions=dims)

    if mode == "ollama":
        base_url = settings.embedding_base_url or "http://localhost:11434/v1"
        return OpenAICompatibleEmbeddingProvider(
            provider_name="ollama",
            base_url=base_url,
            model=settings.embedding_model or "nomic-embed-text",
            api_key=settings.embedding_api_key,
            dimensions=dims,
            timeout=settings.embedding_timeout_seconds,
            client_factory=client_factory,
        )

    if mode == "openai" or (mode == "auto" and settings.embedding_api_key):
        if not settings.embedding_api_key:
            logger.warning("EMBEDDING_PROVIDER=openai without EMBEDDING_API_KEY; falling back to local")
            return LocalHashEmbeddingProvider(dimensions=dims)
        return OpenAICompatibleEmbeddingProvider(
            provider_name="openai",
            base_url=settings.embedding_base_url or "https://api.openai.com/v1",
            model=settings.embedding_model or "text-embedding-3-small",
            api_key=settings.embedding_api_key,
            dimensions=dims,
            timeout=settings.embedding_timeout_seconds,
            client_factory=client_factory,
        )

    return LocalHashEmbeddingProvider(dimensions=dims)
