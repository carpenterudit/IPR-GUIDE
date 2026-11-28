"""Base search provider contract, normalized source DTO, and strict URL/metadata helpers."""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from urllib.parse import urlparse

from app.schemas.discovery import GeneratedQueriesPayload

_HTML_TAG_RE = re.compile(r"<[^>]+>")


def sanitize_http_url(raw_url: str | None) -> str | None:
    """Validate URL is a well-formed http/https URL; return None otherwise (never invent URLs)."""
    if not raw_url or not isinstance(raw_url, str):
        return None
    cleaned = raw_url.strip()
    if not cleaned:
        return None
    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        return None
    return cleaned


def clean_abstract_text(raw_text: str | None) -> str | None:
    """Strip XML/JATS/HTML tags and normalize whitespace from retrieved abstracts."""
    if not raw_text or not isinstance(raw_text, str):
        return None
    no_tags = _HTML_TAG_RE.sub(" ", raw_text)
    collapsed = re.sub(r"\s+", " ", no_tags).strip()
    collapsed = re.sub(r"\s+([.,;:!?])", r"\1", collapsed)
    return collapsed or None


def normalize_doi(raw_doi: str | None) -> str | None:
    """Normalize DOI values (e.g. strip https://doi.org/ prefix) without inventing data."""
    if not raw_doi or not isinstance(raw_doi, str):
        return None
    cleaned = raw_doi.strip()
    for prefix in ("https://doi.org/", "http://doi.org/", "doi:", "DOI:"):
        if cleaned.lower().startswith(prefix.lower()):
            cleaned = cleaned[len(prefix) :].strip()
    cleaned = cleaned.lower()
    return cleaned[:160] if cleaned else None


@dataclass(frozen=True)
class NormalizedSourceCandidate:
    """Provider-normalized external publication or demo patent record."""

    source_provider: str
    source_type: str  # "research_paper" | "preprint" | "patent"
    title: str
    abstract: str | None
    authors: list[str]
    publication_date: str | None
    doi: str | None
    external_id: str | None
    publication_number: str | None
    original_url: str | None
    is_demo_data: bool = False
    raw_metadata: dict[str, object] | None = None
    retrieved_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass(frozen=True)
class ProviderSearchOutcome:
    """Outcome of executing a single external or demo search provider."""

    provider_key: str
    query_used: str
    status: str  # "success" | "empty" | "failed" | "timeout" | "rate_limited" | "skipped"
    results: list[NormalizedSourceCandidate] = field(default_factory=list)
    error_detail: str | None = None
    duration_ms: int = 0


class BaseSearchProvider(ABC):
    """Abstract adapter interface implemented by all prior-art search providers."""

    provider_key: str = "base"
    display_name: str = "Base Provider"

    @abstractmethod
    async def search(
        self,
        queries: GeneratedQueriesPayload,
        max_results: int,
    ) -> ProviderSearchOutcome:
        """Execute search against provider and return normalized results or isolated error."""
