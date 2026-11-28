"""Concurrent search provider execution, error isolation, and cross-source deduplication."""

from __future__ import annotations

import asyncio
import re
from dataclasses import replace

from app.core.config import Settings, get_settings
from app.schemas.discovery import GeneratedQueriesPayload
from app.services.search.arxiv import ArxivSearchProvider
from app.services.search.base import (
    BaseSearchProvider,
    NormalizedSourceCandidate,
    ProviderSearchOutcome,
)
from app.services.search.crossref import CrossrefSearchProvider
from app.services.search.demo_patents import DemoPatentCorpusProvider
from app.services.search.openalex import OpenAlexSearchProvider
from app.services.search.patentsview import PatentsViewSearchProvider


def _normalized_title_key(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()


def deduplicate_sources(
    candidates: list[NormalizedSourceCandidate],
) -> list[NormalizedSourceCandidate]:
    """Deduplicate retrieved records across DOI, (provider, external_id), and normalized title."""
    deduped: list[NormalizedSourceCandidate] = []
    by_doi: dict[str, int] = {}
    by_ext: dict[tuple[str, str], int] = {}
    by_title: dict[str, int] = {}

    for cand in candidates:
        existing_idx: int | None = None
        if cand.doi and cand.doi in by_doi:
            existing_idx = by_doi[cand.doi]
        elif cand.external_id and (cand.source_provider, cand.external_id) in by_ext:
            existing_idx = by_ext[(cand.source_provider, cand.external_id)]
        else:
            t_key = _normalized_title_key(cand.title)
            if t_key and t_key in by_title:
                existing_idx = by_title[t_key]

        if existing_idx is not None:
            # Enrich missing metadata (e.g. abstract, authors, url) without overwriting primary attribution
            prev = deduped[existing_idx]
            deduped[existing_idx] = replace(
                prev,
                abstract=prev.abstract or cand.abstract,
                authors=prev.authors or cand.authors,
                publication_date=prev.publication_date or cand.publication_date,
                doi=prev.doi or cand.doi,
                original_url=prev.original_url or cand.original_url,
            )
            continue

        idx = len(deduped)
        deduped.append(cand)
        if cand.doi:
            by_doi[cand.doi] = idx
        if cand.external_id:
            by_ext[(cand.source_provider, cand.external_id)] = idx
        t_key = _normalized_title_key(cand.title)
        if t_key:
            by_title[t_key] = idx

    return deduped


def build_default_providers(
    settings: Settings,
    provider_settings_override: dict[str, Settings] | None = None,
) -> dict[str, BaseSearchProvider]:
    """Instantiate all supported search providers with current or per-provider settings."""
    ovr = provider_settings_override or {}
    return {
        "openalex": OpenAlexSearchProvider(settings=ovr.get("openalex", settings)),
        "crossref": CrossrefSearchProvider(settings=ovr.get("crossref", settings)),
        "arxiv": ArxivSearchProvider(settings=ovr.get("arxiv", settings)),
        "demo_patent_corpus": DemoPatentCorpusProvider(
            settings=ovr.get("demo_patent_corpus", settings)
        ),
        "patentsview": PatentsViewSearchProvider(
            settings=ovr.get("patentsview", settings)
        ),
    }


async def execute_discovery_search(
    queries: GeneratedQueriesPayload,
    selected_providers: list[str] | None = None,
    max_results_per_provider: int | None = None,
    settings: Settings | None = None,
    providers_override: dict[str, BaseSearchProvider] | None = None,
    provider_settings_override: dict[str, Settings] | None = None,
) -> tuple[list[ProviderSearchOutcome], list[NormalizedSourceCandidate]]:
    """Run selected providers concurrently with full per-provider error isolation."""
    cfg = settings or get_settings()
    provider_map = providers_override or build_default_providers(
        cfg, provider_settings_override=provider_settings_override
    )
    ovr = provider_settings_override or {}

    keys = (
        [k for k in selected_providers if k in provider_map]
        if selected_providers
        else ["openalex", "crossref", "arxiv", "demo_patent_corpus"]
    )
    if not keys:
        keys = ["openalex", "crossref", "arxiv", "demo_patent_corpus"]

    async def _run_one(key: str) -> ProviderSearchOutcome:
        provider = provider_map[key]
        provider_cfg = ovr.get(key)
        effective_limit = (
            max_results_per_provider
            if max_results_per_provider is not None
            else (
                provider_cfg.search_max_results_per_provider
                if provider_cfg is not None
                else cfg.search_max_results_per_provider
            )
        )
        if provider_cfg is not None and max_results_per_provider is not None:
            effective_limit = min(
                effective_limit, provider_cfg.search_max_results_per_provider
            )
        try:
            return await provider.search(queries=queries, max_results=effective_limit)
        except Exception as exc:  # Defensive isolation guard
            return ProviderSearchOutcome(
                provider_key=key,
                query_used=queries.primary_query,
                status="failed",
                error_detail=f"Unexpected provider failure ({exc.__class__.__name__}).",
            )

    outcomes = list(await asyncio.gather(*(_run_one(k) for k in keys)))
    all_candidates: list[NormalizedSourceCandidate] = []
    for outcome in outcomes:
        all_candidates.extend(outcome.results)

    return outcomes, deduplicate_sources(all_candidates)
