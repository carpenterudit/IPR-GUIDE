"""Standalone Patent & Research Search orchestration (M9.2.1).

Executes keyword search across existing M5 search providers without creating,
modifying, or exposing any invention records.
"""

from __future__ import annotations

import logging
import math
import re

from fastapi import status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.core.logging import redact_sensitive_text
from app.schemas.discovery import (
    GeneratedQueriesPayload,
    StandaloneProviderStatus,
    StandaloneProviderStatusValue,
    StandaloneSearchResponse,
    StandaloneSearchResultItem,
)
from app.services.admin_data_sources_service import resolve_provider_runtime_configs
from app.services.search.base import BaseSearchProvider, sanitize_http_url
from app.services.search.manager import execute_discovery_search
from app.services.search.ranking import rank_standalone_candidates

logger = logging.getLogger(__name__)

STANDALONE_SEARCH_DISCLAIMER = (
    "Preliminary keyword search results and algorithmic relevance estimates do NOT "
    "establish legal novelty, patentability, infringement, or freedom-to-operate, and "
    "do not guarantee complete coverage of global patent offices or literature."
)

SUPPORTED_STANDALONE_PROVIDERS: tuple[str, ...] = (
    "openalex",
    "crossref",
    "arxiv",
    "demo_patent_corpus",
    "patentsview",
)

PROVIDER_DISPLAY_NAMES: dict[str, str] = {
    "openalex": "OpenAlex",
    "crossref": "Crossref",
    "arxiv": "arXiv",
    "demo_patent_corpus": "Demo Patent Corpus",
    "patentsview": "USPTO PatentsView",
}

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")


def normalize_standalone_query(raw_query: str) -> str:
    """Validate and normalize a keyword search query without invention context."""
    cleaned = _CONTROL_CHARS_RE.sub("", raw_query or "")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) < 2:
        raise AppException(
            code="INVALID_SEARCH_QUERY",
            message="Search query must contain at least 2 non-whitespace characters.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )
    if len(cleaned) > 300:
        raise AppException(
            code="INVALID_SEARCH_QUERY",
            message="Search query cannot exceed 300 characters.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )
    return cleaned


def parse_requested_providers(
    raw_providers: str | None,
    settings: Settings,
    provider_settings_override: dict[str, Settings] | None = None,
) -> list[str]:
    """Parse, validate, and deduplicate requested provider identifiers."""
    if raw_providers is None:
        defaults = ["openalex", "crossref", "arxiv", "demo_patent_corpus"]
        pv_cfg = (provider_settings_override or {}).get("patentsview", settings)
        if pv_cfg.enable_patentsview and pv_cfg.patentsview_api_key.strip():
            defaults.append("patentsview")
        return defaults

    tokens = [part.strip().lower() for part in raw_providers.split(",") if part.strip()]
    if not tokens:
        raise AppException(
            code="INVALID_SEARCH_PROVIDER",
            message="At least one valid provider name must be specified when 'providers' is supplied.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            details={"allowed_providers": list(SUPPORTED_STANDALONE_PROVIDERS)},
        )

    invalid = [tok for tok in tokens if tok not in SUPPORTED_STANDALONE_PROVIDERS]
    if invalid:
        raise AppException(
            code="INVALID_SEARCH_PROVIDER",
            message=f"Unsupported search provider(s): {', '.join(invalid)}.",
            status_code=status.HTTP_400_BAD_REQUEST,
            details={
                "invalid_providers": invalid,
                "allowed_providers": list(SUPPORTED_STANDALONE_PROVIDERS),
            },
        )

    deduped: list[str] = []
    for tok in tokens:
        if tok not in deduped:
            deduped.append(tok)
    return deduped


def _map_provider_status(raw_status: str) -> StandaloneProviderStatusValue:
    if raw_status == "skipped":
        return "disabled"
    if raw_status in {"success", "empty", "failed", "rate_limited", "disabled", "timeout"}:
        return raw_status  # type: ignore[return-value]
    return "failed"


def _sanitize_provider_error(detail: str | None) -> str | None:
    if not detail:
        return None
    return redact_sensitive_text(detail).strip()[:300] or None


async def execute_standalone_search(
    *,
    q: str,
    providers: str | None = None,
    limit: int = 20,
    page: int = 1,
    settings: Settings | None = None,
    providers_override: dict[str, BaseSearchProvider] | None = None,
    db: Session | None = None,
) -> StandaloneSearchResponse:
    """Execute concurrent standalone keyword search across configured M5 providers."""
    cfg = settings or get_settings()
    normalized_query = normalize_standalone_query(q)
    per_provider_settings, _ = resolve_provider_runtime_configs(db, cfg)
    selected_providers = parse_requested_providers(
        providers, cfg, provider_settings_override=per_provider_settings
    )

    if limit < 1 or limit > 50:
        raise AppException(
            code="INVALID_SEARCH_LIMIT",
            message="Result limit must be between 1 and 50.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )
    if page < 1 or page > 20:
        raise AppException(
            code="INVALID_SEARCH_PAGE",
            message="Page must be between 1 and 20.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    queries = GeneratedQueriesPayload(
        primary_query=normalized_query,
        exact_phrase_queries=[f'"{normalized_query}"'] if " " in normalized_query else [],
        keyword_combination_queries=[normalized_query],
        synonym_expanded_queries=[],
        technical_concept_queries=[normalized_query],
    )

    per_provider_limit = min(25, max(limit, cfg.search_max_results_per_provider))
    outcomes, deduped_candidates = await execute_discovery_search(
        queries=queries,
        selected_providers=selected_providers,
        max_results_per_provider=per_provider_limit if not per_provider_settings else None,
        settings=cfg,
        providers_override=providers_override,
        provider_settings_override=per_provider_settings or None,
    )

    warnings: list[str] = []
    provider_statuses: list[StandaloneProviderStatus] = []
    for outcome in outcomes:
        mapped_status = _map_provider_status(outcome.status)
        safe_err = _sanitize_provider_error(outcome.error_detail)
        provider_statuses.append(
            StandaloneProviderStatus(
                provider_key=outcome.provider_key,
                display_name=PROVIDER_DISPLAY_NAMES.get(
                    outcome.provider_key, outcome.provider_key
                ),
                status=mapped_status,
                results_count=len(outcome.results),
                error_detail=safe_err,
                duration_ms=int(outcome.duration_ms or 0),
            )
        )
        if mapped_status in {"failed", "timeout", "rate_limited"}:
            warnings.append(
                f"{PROVIDER_DISPLAY_NAMES.get(outcome.provider_key, outcome.provider_key)}: "
                f"{safe_err or mapped_status}"
            )
        elif mapped_status == "disabled":
            warnings.append(
                f"{PROVIDER_DISPLAY_NAMES.get(outcome.provider_key, outcome.provider_key)}: "
                f"{safe_err or 'Provider is disabled in configuration.'}"
            )

    ranked = rank_standalone_candidates(normalized_query, deduped_candidates)
    total = len(ranked)
    total_pages = max(1, math.ceil(total / limit)) if total > 0 else 1
    start = (page - 1) * limit
    end = start + limit
    page_slice = ranked[start:end]

    result_items: list[StandaloneSearchResultItem] = []
    for item in page_slice:
        cand = item.candidate
        safe_url = sanitize_http_url(cand.original_url)
        limitations: list[str] = []
        if cand.original_url and safe_url is None:
            limitations.append("Unsafe or malformed source URL omitted.")
        if not cand.abstract:
            limitations.append("Abstract not provided by upstream source.")
        if not cand.publication_date:
            limitations.append("Publication date not provided.")
        if cand.is_demo_data:
            limitations.append(
                "Local Demo Patent Corpus entry (illustrative sample dataset, not a live patent feed)."
            )

        result_items.append(
            StandaloneSearchResultItem(
                rank_order=item.rank_order,
                title=cand.title,
                abstract=cand.abstract,
                authors=list(cand.authors or []),
                publication_date=cand.publication_date,
                doi=cand.doi,
                publication_number=cand.publication_number,
                external_id=cand.external_id,
                source=cand.source_provider,
                source_url=safe_url,
                document_type=cand.source_type,
                is_demo_data=bool(cand.is_demo_data),
                relevance_score=item.relevance_score,
                relevance_percent=item.relevance_percent,
                relevance_band=item.relevance_band,  # type: ignore[arg-type]
                score_explanation=item.score_explanation,
                matched_keywords=item.matched_keywords,
                metadata_limitations=limitations,
                retrieved_at=cand.retrieved_at,
            )
        )

    return StandaloneSearchResponse(
        query=normalized_query,
        providers_requested=selected_providers,
        total=total,
        page=page,
        limit=limit,
        total_pages=total_pages,
        has_more=(end < total),
        provider_statuses=provider_statuses,
        warnings=list(dict.fromkeys(warnings)),
        legal_disclaimer=STANDALONE_SEARCH_DISCLAIMER,
        results=result_items,
    )
