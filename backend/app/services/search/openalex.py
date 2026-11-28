"""OpenAlex REST API search provider adapter (zero API key required)."""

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


def reconstruct_openalex_abstract(inverted_index: dict[str, list[int]] | None) -> str | None:
    """Reconstruct plain text abstract from OpenAlex abstract_inverted_index."""
    if not inverted_index or not isinstance(inverted_index, dict):
        return None
    positioned: list[tuple[int, str]] = []
    for word, positions in inverted_index.items():
        if not isinstance(positions, list):
            continue
        for pos in positions:
            if isinstance(pos, int) and pos >= 0:
                positioned.append((pos, str(word)))
    if not positioned:
        return None
    positioned.sort(key=lambda pair: pair[0])
    return clean_abstract_text(" ".join(word for _, word in positioned))


class OpenAlexSearchProvider(BaseSearchProvider):
    """Queries OpenAlex /works API and normalizes scholarly publications."""

    provider_key = "openalex"
    display_name = "OpenAlex"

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
        if not self.settings.enable_openalex:
            return ProviderSearchOutcome(
                provider_key=self.provider_key,
                query_used=query_str,
                status="skipped",
                error_detail="OpenAlex provider is disabled in configuration.",
            )

        url = "https://api.openalex.org/works"
        params = {
            "search": query_str,
            "per-page": str(max_results),
            "mailto": self.settings.polite_email,
        }
        headers = {"User-Agent": f"IPRGuide/0.1 (mailto:{self.settings.polite_email})"}

        attempts = self.settings.search_max_retries + 1
        last_status = "failed"
        last_err = "Unknown OpenAlex error"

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
                    last_err = "OpenAlex API rate limit exceeded (HTTP 429)."
                    retry_after = min(
                        float(resp.headers.get("Retry-After", "0.5") or 0.5), 2.0
                    )
                    if attempt < attempts:
                        await asyncio.sleep(retry_after)
                        continue
                    break

                if resp.status_code >= 500:
                    last_status = "failed"
                    last_err = f"OpenAlex server returned HTTP {resp.status_code}."
                    if attempt < attempts:
                        await asyncio.sleep(0.2 * attempt)
                        continue
                    break

                if resp.status_code >= 400:
                    last_status = "failed"
                    last_err = f"OpenAlex rejected query with HTTP {resp.status_code}."
                    break

                data = resp.json()
                raw_results = data.get("results") or []
                normalized = [self._normalize_work(item) for item in raw_results if item.get("title")]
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
                last_err = "OpenAlex request timed out."
                if attempt < attempts:
                    await asyncio.sleep(0.2 * attempt)
            except (httpx.TransportError, ValueError) as exc:
                last_status = "failed"
                last_err = f"OpenAlex request error ({exc.__class__.__name__})."
                if attempt < attempts:
                    await asyncio.sleep(0.2 * attempt)

        duration_ms = int((time.perf_counter() - started) * 1000)
        logger.warning("OpenAlex search ended with status=%s: %s", last_status, last_err)
        return ProviderSearchOutcome(
            provider_key=self.provider_key,
            query_used=query_str,
            status=last_status,
            error_detail=last_err,
            duration_ms=duration_ms,
        )

    def _normalize_work(self, item: dict[str, Any]) -> NormalizedSourceCandidate:
        doi = normalize_doi(item.get("doi"))
        ext_id = str(item.get("id") or "").strip() or None
        primary_loc = item.get("primary_location") or {}
        original_url = next(
            (
                valid
                for candidate_url in (
                    primary_loc.get("landing_page_url"),
                    f"https://doi.org/{doi}" if doi else None,
                    ext_id,
                )
                if (valid := sanitize_http_url(candidate_url)) is not None
            ),
            None,
        )
        authors = []
        for auth in item.get("authorships") or []:
            author_obj = auth.get("author") or {}
            name = str(author_obj.get("display_name") or "").strip()
            if name:
                authors.append(name)

        pub_date = (
            str(item.get("publication_date") or "").strip()
            or (str(item.get("publication_year")) if item.get("publication_year") else None)
        )
        abstract = reconstruct_openalex_abstract(item.get("abstract_inverted_index"))
        return NormalizedSourceCandidate(
            source_provider=self.provider_key,
            source_type="research_paper",
            title=str(item.get("title") or "").strip(),
            abstract=abstract,
            authors=authors[:15],
            publication_date=pub_date or None,
            doi=doi,
            external_id=ext_id[:160] if ext_id else None,
            publication_number=doi,
            original_url=original_url,
            is_demo_data=False,
            raw_metadata={"openalex_type": item.get("type"), "cited_by_count": item.get("cited_by_count")},
        )
