"""Configurable semantic embedding providers with strict dimension/NaN validation and TF-IDF fallback."""

from __future__ import annotations

import hashlib
import logging
import math
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

import httpx

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


class EmbeddingProviderError(Exception):
    """Raised when an embedding provider fails, times out, or returns invalid vectors."""


@dataclass(frozen=True)
class EmbeddingComputationOutcome:
    """Result of embedding-based similarity calculation (or fallback notice)."""

    similarities: dict[str, float] = field(default_factory=dict)
    provider_used: str | None = None
    model_used: str | None = None
    dimensions: int | None = None
    is_fallback: bool = False
    warnings: list[str] = field(default_factory=list)


def validate_embedding_vector(
    vec: Any,
    expected_dim: int | None = None,
) -> list[float]:
    """Validate that a vector is a non-empty list of finite floats with non-zero norm."""
    if not isinstance(vec, list) or not vec:
        raise EmbeddingProviderError("Embedding vector is empty or not a list.")
    if expected_dim is not None and len(vec) != expected_dim:
        raise EmbeddingProviderError(
            f"Embedding dimension mismatch: expected {expected_dim}, got {len(vec)}."
        )

    cleaned: list[float] = []
    norm_sq = 0.0
    for val in vec:
        if not isinstance(val, (int, float)) or isinstance(val, bool):
            raise EmbeddingProviderError("Embedding vector contains non-numeric values.")
        fval = float(val)
        if not math.isfinite(fval):
            raise EmbeddingProviderError("Embedding vector contains NaN or infinite values.")
        cleaned.append(fval)
        norm_sq += fval * fval

    if norm_sq <= 1e-12:
        raise EmbeddingProviderError("Embedding vector has zero L2 norm.")
    return cleaned


def cosine_similarity_dense(
    vec_a: list[float],
    vec_b: list[float],
    expected_dim: int | None = None,
) -> float:
    """Compute validated L2-normalized cosine similarity clamped to [0.0, 1.0]."""
    va = validate_embedding_vector(vec_a, expected_dim=expected_dim)
    vb = validate_embedding_vector(vec_b, expected_dim=len(va))

    dot = sum(a * b for a, b in zip(va, vb))
    norm_a = math.sqrt(sum(a * a for a in va))
    norm_b = math.sqrt(sum(b * b for b in vb))
    raw = dot / (norm_a * norm_b)
    # Clamp cosine [-1, 1] -> [0, 1] cleanly for non-negative similarity reporting
    return round(min(1.0, max(0.0, raw)), 4)


class BaseEmbeddingProvider(ABC):
    """Abstract interface for semantic text embedding providers."""

    provider_key: str
    model_name: str

    @abstractmethod
    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Return one validated dense vector per input text."""


class GeminiEmbeddingProvider(BaseEmbeddingProvider):
    """Gemini REST batchEmbedContents provider with timeout, error handling, and validation."""

    provider_key = "gemini_embedding"

    def __init__(
        self,
        settings: Settings | None = None,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.model_name = self.settings.gemini_embedding_model
        self._http_client = http_client

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        if not self.settings.gemini_api_key.strip():
            raise EmbeddingProviderError("GEMINI_API_KEY is not configured for embeddings.")

        model_path = (
            self.model_name
            if self.model_name.startswith("models/")
            else f"models/{self.model_name}"
        )
        url = f"{self.settings.gemini_api_base_url.rstrip('/')}/{model_path}:batchEmbedContents"
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self.settings.gemini_api_key,
        }
        payload = {
            "requests": [
                {
                    "model": model_path,
                    "content": {"parts": [{"text": t[:8000] if t.strip() else " "}]},
                }
                for t in texts
            ]
        }

        try:
            if self._http_client is not None:
                resp = await self._http_client.post(
                    url,
                    json=payload,
                    headers=headers,
                    timeout=self.settings.ai_timeout_seconds,
                )
            else:
                async with httpx.AsyncClient(timeout=self.settings.ai_timeout_seconds) as client:
                    resp = await client.post(url, json=payload, headers=headers)
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            raise EmbeddingProviderError(f"Embedding request failed or timed out: {exc}") from exc

        if resp.status_code >= 400:
            raise EmbeddingProviderError(
                f"Embedding provider returned HTTP {resp.status_code}."
            )

        try:
            body = resp.json()
        except ValueError as exc:
            raise EmbeddingProviderError("Embedding provider returned malformed JSON.") from exc

        embeddings = body.get("embeddings")
        if not isinstance(embeddings, list) or len(embeddings) != len(texts):
            raise EmbeddingProviderError(
                "Embedding response length mismatch or missing 'embeddings' field."
            )

        vectors: list[list[float]] = []
        target_dim = self.settings.expected_embedding_dim
        for item in embeddings:
            values = item.get("values") if isinstance(item, dict) else None
            vec = validate_embedding_vector(values, expected_dim=target_dim)
            if target_dim is None:
                target_dim = len(vec)
            vectors.append(vec)
        return vectors


class LocalHashEmbeddingProvider(BaseEmbeddingProvider):
    """Lightweight deterministic character-ngrams + token hash projection (zero external network)."""

    provider_key = "local_hash_embedding"

    def __init__(self, dim: int = 64) -> None:
        self.model_name = f"hash-proj-{dim}d"
        self.dim = dim

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        from app.services.similarity.tfidf import tokenize_technical_terms

        vectors: list[list[float]] = []
        for text in texts:
            vec = [0.0] * self.dim
            tokens = tokenize_technical_terms(text)
            if not tokens:
                vec[0] = 1.0
                vectors.append(vec)
                continue
            for tok in tokens:
                digest = hashlib.sha256(tok.encode("utf-8")).digest()
                idx = int.from_bytes(digest[:4], "big") % self.dim
                sign = 1.0 if digest[4] % 2 == 0 else -1.0
                vec[idx] += sign
            norm = math.sqrt(sum(x * x for x in vec))
            if norm <= 1e-12:
                vec[0] = 1.0
                vectors.append(vec)
            else:
                vectors.append([x / norm for x in vec])
        return vectors


def build_embedding_provider(
    settings: Settings,
    http_client: httpx.AsyncClient | None = None,
) -> BaseEmbeddingProvider | None:
    """Return configured embedding provider or None if disabled."""
    if settings.embedding_provider == "none":
        return None
    if settings.embedding_provider == "gemini":
        return GeminiEmbeddingProvider(settings=settings, http_client=http_client)
    if settings.embedding_provider == "local_hash":
        dim = settings.expected_embedding_dim or 64
        return LocalHashEmbeddingProvider(dim=dim)
    return None


async def compute_source_embedding_similarities(
    invention_text: str,
    source_texts_by_id: dict[str, str],
    settings: Settings,
    provider_override: BaseEmbeddingProvider | None = None,
    http_client: httpx.AsyncClient | None = None,
) -> EmbeddingComputationOutcome:
    """Compute invention-to-source embedding similarities with automatic deterministic fallback."""
    if not source_texts_by_id or not invention_text.strip():
        return EmbeddingComputationOutcome(is_fallback=False)

    provider = provider_override or build_embedding_provider(settings, http_client=http_client)
    if provider is None:
        return EmbeddingComputationOutcome(is_fallback=False)

    # Check API key upfront for Gemini so fallback reason is crystal clear
    if isinstance(provider, GeminiEmbeddingProvider) and not settings.gemini_api_key.strip():
        msg = "Gemini embedding provider skipped (GEMINI_API_KEY not configured); using deterministic TF-IDF."
        return EmbeddingComputationOutcome(is_fallback=True, warnings=[msg])

    ordered_ids = list(source_texts_by_id.keys())
    texts = [invention_text] + [source_texts_by_id[sid] for sid in ordered_ids]

    try:
        vectors = await provider.embed_texts(texts)
        if len(vectors) != len(texts):
            raise EmbeddingProviderError("Returned embedding vector count did not match inputs.")

        inv_vec = validate_embedding_vector(vectors[0], expected_dim=settings.expected_embedding_dim)
        dim = len(inv_vec)
        sims: dict[str, float] = {}
        for sid, raw_vec in zip(ordered_ids, vectors[1:]):
            sims[sid] = cosine_similarity_dense(inv_vec, raw_vec, expected_dim=dim)

        return EmbeddingComputationOutcome(
            similarities=sims,
            provider_used=provider.provider_key,
            model_used=provider.model_name,
            dimensions=dim,
            is_fallback=False,
            warnings=[],
        )
    except EmbeddingProviderError as exc:
        logger.warning("Embedding provider failed, falling back to deterministic TF-IDF: %s", exc)
        return EmbeddingComputationOutcome(
            similarities={},
            provider_used=None,
            is_fallback=True,
            warnings=[
                f"Embedding provider unavailable ({exc}); fell back to deterministic TF-IDF cosine similarity."
            ],
        )
