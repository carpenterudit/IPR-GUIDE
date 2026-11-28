"""Crossref REST API search provider adapter (zero API key required)."""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

import httpx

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

logger = logging.getLogger(__name__)


def _extract_crossref_date(item: dict[str, Any]) -> str | None:
    for key in ("published-print", "published-online", "issued", "created"):
        block = item.get(key)
        if isinstance(block, dict):
            parts = block.get("date-parts")
            if isinstance(parts, list) and parts and isinstance(parts[0], list) and parts[0]:
                segs = [str(p).zfill(2) if idx > 0 else str(p) for idx, p in enumerate(parts[0][:3])]
                return "-".join(segs)
    return None


class CrossrefSearchProvider(BaseSearchProvider):
    """Queries Crossref /works API and normalizes DOI publication records."""

    provider_key = "crossref"
    display_name = "Crossref"

    def __init__(
        self,
        settings: Settings | None = None,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self._http_client = http_client

    async def search(
        self,
        queries: GeneratedQueriesPayload,
        max_results: int,
    ) -> ProviderSearchOutcome:
        started = time.perf_counter()
        query_str = queries.primary_query
        if not self.settings.enable_crossref:
            return ProviderSearchOutcome(
                provider_key=self.provider_key,
                query_used=query_str,
                status="skipped",
                error_detail="Crossref provider is disabled in configuration.",
            )

        url = "https://api.crossref.org/works"
        params = {"query": query_str, "rows": str(max_results)}
        headers = {"User-Agent": f"IPRGuide/0.1 (mailto:{self.settings.polite_email})"}

        attempts = self.settings.search_max_retries + 1
        last_status = "failed"
        last_err = "Unknown Crossref error"

        for attempt in range(1, attempts + 1):
            try:
                if self._http_client is not None:
                    resp = await self._http_client.get(
                        url,
                        params=params,
                        headers=headers,
                        timeout=self.settings.search_timeout_seconds,
                    )
                else:
                    async with httpx.AsyncClient(
                        timeout=self.settings.search_timeout_seconds
                    ) as client:
                        resp = await client.get(url, params=params, headers=headers)

                if resp.status_code == 429:
                    last_status = "rate_limited"
                    last_err = "Crossref API rate limit exceeded (HTTP 429)."
                    if attempt < attempts:
                        await asyncio.sleep(0.5)
                        continue
                    break

                if resp.status_code >= 500:
                    last_status = "failed"
                    last_err = f"Crossref server returned HTTP {resp.status_code}."
                    if attempt < attempts:
                        await asyncio.sleep(0.2 * attempt)
                        continue
                    break

                if resp.status_code >= 400:
                    last_status = "failed"
                    last_err = f"Crossref rejected query with HTTP {resp.status_code}."
                    break

                data = resp.json()
                raw_items = (data.get("message") or {}).get("items") or []
                normalized = []
                for item in raw_items:
                    candidate = self._normalize_item(item)
                    if candidate is not None:
                        normalized.append(candidate)

                duration_ms = int((time.perf_counter() - started) * 1000)
                return ProviderSearchOutcome(
                    provider_key=self.provider_key,
                    query_used=query_str,
                    status="success" if normalized else "empty",
                    results=normalized,
                    duration_ms=duration_ms,
                )
            except httpx.TimeoutException:
                last_status = "timeout"
                last_err = "Crossref request timed out."
                if attempt < attempts:
                    await asyncio.sleep(0.2 * attempt)
            except (httpx.TransportError, ValueError) as exc:
                last_status = "failed"
                last_err = f"Crossref request error ({exc.__class__.__name__})."
                if attempt < attempts:
                    await asyncio.sleep(0.2 * attempt)

        duration_ms = int((time.perf_counter() - started) * 1000)
        logger.warning("Crossref search ended with status=%s: %s", last_status, last_err)
        return ProviderSearchOutcome(
            provider_key=self.provider_key,
            query_used=query_str,
            status=last_status,
            error_detail=last_err,
            duration_ms=duration_ms,
        )

    def _normalize_item(self, item: dict[str, Any]) -> NormalizedSourceCandidate | None:
        titles = item.get("title") or []
        title = str(titles[0]).strip() if titles else ""
        if not title:
            return None

        doi = normalize_doi(item.get("DOI"))
        authors: list[str] = []
        for auth in item.get("author") or []:
            given = str(auth.get("given") or "").strip()
            family = str(auth.get("family") or "").strip()
            full = " ".join(p for p in (given, family) if p)
            if full:
                authors.append(full)

        raw_url = item.get("URL") or (f"https://doi.org/{doi}" if doi else None)
        return NormalizedSourceCandidate(
            source_provider=self.provider_key,
            source_type="research_paper",
            title=title,
            abstract=clean_abstract_text(item.get("abstract")),
            authors=authors[:15],
            publication_date=_extract_crossref_date(item),
            doi=doi,
            external_id=doi,
            publication_number=doi,
            original_url=sanitize_http_url(raw_url),
            is_demo_data=False,
            raw_metadata={"crossref_type": item.get("type")},
        )
