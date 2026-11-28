"""arXiv Atom API search provider adapter (zero API key required)."""

from __future__ import annotations

import asyncio
import logging
import re
import time
import xml.etree.ElementTree as ET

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

_ATOM_NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "arxiv": "http://arxiv.org/schemas/atom",
}


class ArxivSearchProvider(BaseSearchProvider):
    """Queries arXiv Atom API and normalizes preprint records."""

    provider_key = "arxiv"
    display_name = "arXiv"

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
        terms = [tok for tok in re.findall(r"[A-Za-z0-9\-]{2,}", queries.primary_query)][:6]
        query_expr = " AND ".join(f"all:{t}" for t in terms) if terms else f"all:{queries.primary_query}"

        if not self.settings.enable_arxiv:
            return ProviderSearchOutcome(
                provider_key=self.provider_key,
                query_used=query_expr,
                status="skipped",
                error_detail="arXiv provider is disabled in configuration.",
            )

        url = "https://export.arxiv.org/api/query"
        params = {
            "search_query": query_expr,
            "start": "0",
            "max_results": str(max_results),
            "sortBy": "relevance",
        }
        headers = {"User-Agent": f"IPRGuide/0.1 (mailto:{self.settings.polite_email})"}

        attempts = self.settings.search_max_retries + 1
        last_status = "failed"
        last_err = "Unknown arXiv error"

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
                    last_err = "arXiv API rate limit exceeded (HTTP 429)."
                    if attempt < attempts:
                        await asyncio.sleep(0.5)
                        continue
                    break

                if resp.status_code >= 500:
                    last_status = "failed"
                    last_err = f"arXiv server returned HTTP {resp.status_code}."
                    if attempt < attempts:
                        await asyncio.sleep(0.2 * attempt)
                        continue
                    break

                if resp.status_code >= 400:
                    last_status = "failed"
                    last_err = f"arXiv rejected query with HTTP {resp.status_code}."
                    break

                normalized = self._parse_atom_feed(resp.text)
                duration_ms = int((time.perf_counter() - started) * 1000)
                return ProviderSearchOutcome(
                    provider_key=self.provider_key,
                    query_used=query_expr,
                    status="success" if normalized else "empty",
                    results=normalized,
                    duration_ms=duration_ms,
                )
            except httpx.TimeoutException:
                last_status = "timeout"
                last_err = "arXiv request timed out."
                if attempt < attempts:
                    await asyncio.sleep(0.2 * attempt)
            except (httpx.TransportError, ET.ParseError) as exc:
                last_status = "failed"
                last_err = f"arXiv request/XML parse error ({exc.__class__.__name__})."
                if attempt < attempts:
                    await asyncio.sleep(0.2 * attempt)

        duration_ms = int((time.perf_counter() - started) * 1000)
        logger.warning("arXiv search ended with status=%s: %s", last_status, last_err)
        return ProviderSearchOutcome(
            provider_key=self.provider_key,
            query_used=query_expr,
            status=last_status,
            error_detail=last_err,
            duration_ms=duration_ms,
        )

    def _parse_atom_feed(self, xml_text: str) -> list[NormalizedSourceCandidate]:
        root = ET.fromstring(xml_text)
        entries: list[NormalizedSourceCandidate] = []
        for entry in root.findall("atom:entry", _ATOM_NS):
            title_el = entry.find("atom:title", _ATOM_NS)
            title = re.sub(r"\s+", " ", (title_el.text or "")).strip() if title_el is not None else ""
            if not title:
                continue

            id_el = entry.find("atom:id", _ATOM_NS)
            raw_id = (id_el.text or "").strip() if id_el is not None else ""
            arxiv_id = raw_id.rsplit("/", 1)[-1] if raw_id else None

            summary_el = entry.find("atom:summary", _ATOM_NS)
            abstract = clean_abstract_text(summary_el.text if summary_el is not None else None)

            published_el = entry.find("atom:published", _ATOM_NS)
            pub_date = (
                (published_el.text or "").strip()[:10]
                if published_el is not None and published_el.text
                else None
            )

            doi_el = entry.find("arxiv:doi", _ATOM_NS)
            doi = normalize_doi(doi_el.text if doi_el is not None else None)

            authors: list[str] = []
            for auth_el in entry.findall("atom:author", _ATOM_NS):
                name_el = auth_el.find("atom:name", _ATOM_NS)
                if name_el is not None and name_el.text and name_el.text.strip():
                    authors.append(name_el.text.strip())

            entries.append(
                NormalizedSourceCandidate(
                    source_provider=self.provider_key,
                    source_type="preprint",
                    title=title,
                    abstract=abstract,
                    authors=authors[:15],
                    publication_date=pub_date,
                    doi=doi,
                    external_id=arxiv_id[:160] if arxiv_id else None,
                    publication_number=f"arXiv:{arxiv_id}" if arxiv_id else doi,
                    original_url=sanitize_http_url(raw_id),
                    is_demo_data=False,
                )
            )
        return entries
