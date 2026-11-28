"""Local curated Demo Patent Corpus provider (explicitly marked is_demo_data=True)."""

from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any

from app.core.config import Settings, get_settings
from app.schemas.discovery import GeneratedQueriesPayload
from app.services.search.base import (
    BaseSearchProvider,
    NormalizedSourceCandidate,
    ProviderSearchOutcome,
    clean_abstract_text,
    normalize_doi,
    sanitize_http_url,
)

_DEFAULT_CORPUS_PATH = Path(__file__).resolve().parents[2] / "data" / "demo_patents.json"


def _tokenize(text: str) -> set[str]:
    return set(re.findall(r"[A-Za-z0-9\-]{3,}", text.lower()))


class DemoPatentCorpusProvider(BaseSearchProvider):
    """Searches curated local patent corpus for reproducible demos without external patent keys."""

    provider_key = "demo_patent_corpus"
    display_name = "Local Demo Patent Corpus"

    def __init__(
        self,
        settings: Settings | None = None,
        corpus_path: Path | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.corpus_path = corpus_path or _DEFAULT_CORPUS_PATH

    async def search(
        self,
        queries: GeneratedQueriesPayload,
        max_results: int,
    ) -> ProviderSearchOutcome:
        started = time.perf_counter()
        query_str = " ".join(
            [queries.primary_query]
            + queries.synonym_expanded_queries[:1]
            + queries.keyword_combination_queries[:1]
        ).strip()

        if not self.settings.enable_demo_patent_corpus:
            return ProviderSearchOutcome(
                provider_key=self.provider_key,
                query_used=query_str,
                status="skipped",
                error_detail="Demo patent corpus is disabled in configuration.",
            )

        try:
            raw_records: list[dict[str, Any]] = json.loads(
                self.corpus_path.read_text(encoding="utf-8")
            )
        except Exception as exc:
            return ProviderSearchOutcome(
                provider_key=self.provider_key,
                query_used=query_str,
                status="failed",
                error_detail=f"Unable to read local demo patent corpus ({exc.__class__.__name__}).",
                duration_ms=int((time.perf_counter() - started) * 1000),
            )

        query_tokens = _tokenize(query_str)
        scored_matches: list[tuple[int, NormalizedSourceCandidate]] = []
        for item in raw_records:
            haystack = " ".join(
                [
                    str(item.get("title") or ""),
                    str(item.get("abstract") or ""),
                    " ".join(str(k) for k in (item.get("keywords") or [])),
                ]
            )
            overlap = len(query_tokens & _tokenize(haystack))
            if overlap == 0:
                continue
            scored_matches.append(
                (
                    overlap,
                    NormalizedSourceCandidate(
                        source_provider=self.provider_key,
                        source_type="patent",
                        title=str(item.get("title") or "").strip(),
                        abstract=clean_abstract_text(item.get("abstract")),
                        authors=[str(a) for a in (item.get("authors_or_assignees") or [])],
                        publication_date=item.get("publication_date"),
                        doi=normalize_doi(item.get("doi")),
                        external_id=item.get("external_id"),
                        publication_number=item.get("publication_number"),
                        original_url=sanitize_http_url(item.get("source_url")),
                        is_demo_data=True,
                        raw_metadata={"demo_corpus": True},
                    ),
                )
            )

        scored_matches.sort(key=lambda pair: pair[0], reverse=True)
        results = [cand for _, cand in scored_matches[:max_results]]
        duration_ms = int((time.perf_counter() - started) * 1000)
        return ProviderSearchOutcome(
            provider_key=self.provider_key,
            query_used=queries.primary_query,
            status="success" if results else "empty",
            results=results,
            duration_ms=duration_ms,
        )
