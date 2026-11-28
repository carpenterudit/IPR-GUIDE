"""Optional USPTO PatentsView provider (disabled unless explicitly configured with verified API key)."""

from __future__ import annotations

import time

import httpx

from app.core.config import Settings, get_settings
from app.schemas.discovery import GeneratedQueriesPayload
from app.services.search.base import (
    BaseSearchProvider,
    NormalizedSourceCandidate,
    ProviderSearchOutcome,
    clean_abstract_text,
    sanitize_http_url,
)


class PatentsViewSearchProvider(BaseSearchProvider):
    """Optional PatentsView Search API adapter (skipped by default unless enabled + keyed)."""

    provider_key = "patentsview"
    display_name = "USPTO PatentsView"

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

        if not self.settings.enable_patentsview or not self.settings.patentsview_api_key.strip():
            return ProviderSearchOutcome(
                provider_key=self.provider_key,
                query_used=query_str,
                status="skipped",
                error_detail="PatentsView optional provider is disabled or PATENTSVIEW_API_KEY is not configured.",
                duration_ms=int((time.perf_counter() - started) * 1000),
            )

        url = "https://search.patentsview.org/api/v1/patent/"
        headers = {
            "X-Api-Key": self.settings.patentsview_api_key,
            "Accept": "application/json",
        }
        params = {
            "q": f'{{"_text_any":{{"patent_abstract":"{query_str}"}}}}',
            "f": '["patent_id","patent_title","patent_abstract","patent_date"]',
            "o": f'{{"size":{max_results}}}',
        }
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

            if resp.status_code >= 400:
                return ProviderSearchOutcome(
                    provider_key=self.provider_key,
                    query_used=query_str,
                    status="rate_limited" if resp.status_code == 429 else "failed",
                    error_detail=f"PatentsView returned HTTP {resp.status_code}.",
                    duration_ms=int((time.perf_counter() - started) * 1000),
                )

            data = resp.json()
            patents = data.get("patents") or []
            results = []
            for p in patents:
                pid = str(p.get("patent_id") or "").strip()
                title = str(p.get("patent_title") or "").strip()
                if not title:
                    continue
                results.append(
                    NormalizedSourceCandidate(
                        source_provider=self.provider_key,
                        source_type="patent",
                        title=title,
                        abstract=clean_abstract_text(p.get("patent_abstract")),
                        authors=[],
                        publication_date=p.get("patent_date"),
                        doi=None,
                        external_id=pid or None,
                        publication_number=pid or None,
                        original_url=sanitize_http_url(
                            f"https://patents.google.com/patent/US{pid}" if pid else None
                        ),
                        is_demo_data=False,
                    )
                )
            return ProviderSearchOutcome(
                provider_key=self.provider_key,
                query_used=query_str,
                status="success" if results else "empty",
                results=results,
                duration_ms=int((time.perf_counter() - started) * 1000),
            )
        except httpx.TimeoutException:
            return ProviderSearchOutcome(
                provider_key=self.provider_key,
                query_used=query_str,
                status="timeout",
                error_detail="PatentsView request timed out.",
                duration_ms=int((time.perf_counter() - started) * 1000),
            )
        except (httpx.TransportError, ValueError) as exc:
            return ProviderSearchOutcome(
                provider_key=self.provider_key,
                query_used=query_str,
                status="failed",
                error_detail=f"PatentsView error ({exc.__class__.__name__}).",
                duration_ms=int((time.perf_counter() - started) * 1000),
            )
