"""API, normalization, security, and failure-isolation tests for M9.2.1 Standalone Patent Search."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.database import get_db
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.invention import Invention
from app.models.user import User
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


class _FakeResult:
    def __init__(self, scalar: Any = None) -> None:
        self._scalar = scalar

    def scalar_one_or_none(self) -> Any:
        return self._scalar


class _ReadOnlyAuthSession:
    """In-memory session double verifying standalone search never mutates Invention state."""

    def __init__(self) -> None:
        now = datetime.now(timezone.utc)
        self.user = User(
            user_id=uuid.uuid4(),
            name="Search Tester",
            email="search_tester@example.com",
            password_hash=hash_password("Pass123!"),
            role="user",
            user_category="researcher",
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        self.inventions: dict[uuid.UUID, Invention] = {}
        self.add_calls: list[Any] = []
        self.commit_calls = 0

    def add(self, obj: Any) -> None:
        self.add_calls.append(obj)

    def commit(self) -> None:
        self.commit_calls += 1

    def rollback(self) -> None:
        pass

    def close(self) -> None:
        pass

    def execute(self, stmt: Any) -> _FakeResult:
        sql_text = str(stmt.compile())
        params = stmt.compile().params
        if "FROM users" in sql_text:
            uid = next((v for k, v in params.items() if k.startswith("user_id")), None)
            if uid == self.user.user_id:
                return _FakeResult(scalar=self.user)
        return _FakeResult(scalar=None)


def _auth_headers(db: _ReadOnlyAuthSession) -> dict[str, str]:
    token, _ = create_access_token(db.user.user_id, db.user.role)
    return {"Authorization": f"Bearer {token}"}


def test_m9_search_unauthenticated_and_validation_checks() -> None:
    db = _ReadOnlyAuthSession()
    headers = _auth_headers(db)

    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)

        # 1. Unauthenticated rejection -> 401
        assert client.get("/api/v1/search?q=solar%20mppt").status_code == 401

        # 2. Empty / whitespace / overly short / oversized queries rejected cleanly
        assert client.get("/api/v1/search?q=", headers=headers).status_code == 422
        assert client.get("/api/v1/search?q=%20%20%20", headers=headers).status_code == 422
        assert client.get("/api/v1/search?q=a", headers=headers).status_code == 422
        too_long = "x" * 305
        assert client.get(f"/api/v1/search?q={too_long}", headers=headers).status_code == 422

        # 3. Invalid provider rejection -> 400 and comma-only -> 422
        bad_prov = client.get(
            "/api/v1/search?q=solar%20mppt&providers=google_patents",
            headers=headers,
        )
        assert bad_prov.status_code == 400
        assert bad_prov.json()["error"]["code"] == "INVALID_SEARCH_PROVIDER"

        empty_prov = client.get(
            "/api/v1/search?q=solar%20mppt&providers=,,,",
            headers=headers,
        )
        assert empty_prov.status_code == 422

        # 4. Limit and page boundary validation -> 422
        assert client.get("/api/v1/search?q=solar%20mppt&limit=0", headers=headers).status_code == 422
        assert client.get("/api/v1/search?q=solar%20mppt&limit=51", headers=headers).status_code == 422
        assert client.get("/api/v1/search?q=solar%20mppt&page=0", headers=headers).status_code == 422
    finally:
        app.dependency_overrides.clear()


def test_m9_search_success_dedup_invalid_url_filtering_and_no_invention_created() -> None:
    db = _ReadOnlyAuthSession()
    headers = _auth_headers(db)

    def _openalex_handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "results": [
                    {
                        "id": "https://openalex.org/W9001",
                        "title": "Adaptive Solar MPPT Control Algorithm",
                        "doi": "https://doi.org/10.5555/SOLAR.MPPT.1",
                        "publication_date": "2024-06-15",
                        "abstract_inverted_index": {
                            "Adaptive": [0],
                            "solar": [1],
                            "MPPT": [2],
                            "battery": [3],
                        },
                        "authorships": [{"author": {"display_name": "K. Patel"}}],
                        "primary_location": {"landing_page_url": "https://example.org/solar-mppt"},
                    }
                ]
            },
        )

    def _crossref_handler(_req: httpx.Request) -> httpx.Response:
        # Duplicate DOI of OpenAlex item + missing abstract -> should merge into 1 deduped record!
        return httpx.Response(
            200,
            json={
                "message": {
                    "items": [
                        {
                            "title": ["Adaptive Solar MPPT Control Algorithm"],
                            "DOI": "10.5555/SOLAR.MPPT.1",
                            "URL": "https://dx.doi.org/10.5555/SOLAR.MPPT.1",
                            "author": [{"given": "K.", "family": "Patel"}],
                            "type": "journal-article",
                        }
                    ]
                }
            },
        )

    arxiv_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <entry>
        <id>http://arxiv.org/abs/2501.0001v1</id>
        <published>2025-01-10T00:00:00Z</published>
        <title>MPPT Buck Converter Stability Analysis</title>
        <summary>DC-DC converter control for photovoltaic maximum power point tracking.</summary>
        <author><name>M. Rao</name></author>
      </entry>
    </feed>"""

    class _UnsafeUrlFakeProvider(BaseSearchProvider):
        provider_key = "demo_patent_corpus"

        async def search(self, queries, max_results: int = 8) -> ProviderSearchOutcome:
            return ProviderSearchOutcome(
                provider_key=self.provider_key,
                query_used=queries.primary_query,
                status="success",
                results=[
                    NormalizedSourceCandidate(
                        source_provider="demo_patent_corpus",
                        source_type="patent",
                        title="Photovoltaic MPPT Switching Apparatus",
                        abstract=None,
                        authors=["Demo Inventor"],
                        publication_date=None,
                        doi=None,
                        external_id="DEMO-BAD-URL-1",
                        publication_number="DEMO-US-99999",
                        original_url="javascript:alert(1)",
                        is_demo_data=True,
                    )
                ],
                duration_ms=4,
            )

    cfg = Settings(
        database_url="postgresql+psycopg://u:p@127.0.0.1:5432/db",
        enable_openalex=True,
        enable_crossref=True,
        enable_arxiv=True,
        enable_demo_patent_corpus=True,
        enable_patentsview=False,
    )

    oa_client = httpx.AsyncClient(transport=httpx.MockTransport(_openalex_handler))
    cr_client = httpx.AsyncClient(transport=httpx.MockTransport(_crossref_handler))
    ax_client = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _r: httpx.Response(200, text=arxiv_xml))
    )

    mock_providers = {
        "openalex": OpenAlexSearchProvider(settings=cfg, http_client=oa_client),
        "crossref": CrossrefSearchProvider(settings=cfg, http_client=cr_client),
        "arxiv": ArxivSearchProvider(settings=cfg, http_client=ax_client),
        "demo_patent_corpus": _UnsafeUrlFakeProvider(),
        "patentsview": PatentsViewSearchProvider(settings=cfg),
    }

    app.dependency_overrides[get_db] = lambda: db
    try:
        with (
            patch("app.services.search.standalone.get_settings", return_value=cfg),
            patch("app.services.search.manager.build_default_providers", return_value=mock_providers),
        ):
            client = TestClient(app)

            # Full multi-provider search (explicitly requesting patentsview too to verify disabled status)
            resp = client.get(
                "/api/v1/search?q=%20%20solar%20%20mppt%20&providers=openalex,crossref,arxiv,demo_patent_corpus,patentsview&limit=10&page=1",
                headers=headers,
            )
            assert resp.status_code == 200
            body = resp.json()
            assert body["query"] == "solar mppt"
            assert "not establish legal novelty" in body["legal_disclaimer"].lower()
            # 1 OpenAlex (Crossref duplicate DOI collapsed) + 1 arXiv + 1 Demo = 3
            assert body["total"] == 3
            assert len(body["results"]) == 3

            status_by_key = {s["provider_key"]: s for s in body["provider_statuses"]}
            assert status_by_key["openalex"]["status"] == "success"
            assert status_by_key["crossref"]["status"] == "success"
            assert status_by_key["arxiv"]["status"] == "success"
            assert status_by_key["demo_patent_corpus"]["status"] == "success"
            assert status_by_key["patentsview"]["status"] == "disabled"

            # Check invalid URL stripping & limitations disclosure + score disclaimer
            unsafe_item = next(
                r for r in body["results"] if r["publication_number"] == "DEMO-US-99999"
            )
            assert unsafe_item["source_url"] is None
            assert any("Unsafe or malformed source URL omitted" in m for m in unsafe_item["metadata_limitations"])
            assert "Not a Legal Novelty or Patentability Score" in unsafe_item["score_label"]

            # Provider-specific filtering -> only arxiv
            filtered_resp = client.get(
                "/api/v1/search?q=solar%20mppt&providers=arxiv",
                headers=headers,
            )
            assert filtered_resp.status_code == 200
            fdata = filtered_resp.json()
            assert fdata["providers_requested"] == ["arxiv"]
            assert fdata["total"] == 1
            assert fdata["results"][0]["source"] == "arxiv"

            # Verify ZERO Invention rows created and ZERO DB writes triggered
            assert len(db.inventions) == 0
            assert len(db.add_calls) == 0
            assert db.commit_calls == 0
    finally:
        app.dependency_overrides.clear()


def test_m9_search_provider_isolation_rate_limit_timeout_and_empty_results() -> None:
    db = _ReadOnlyAuthSession()
    headers = _auth_headers(db)
    cfg = Settings(
        database_url="postgresql+psycopg://u:p@127.0.0.1:5432/db",
        enable_openalex=True,
        enable_crossref=True,
        enable_arxiv=True,
        enable_demo_patent_corpus=True,
        search_max_retries=0,
    )

    oa_rate_limited = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _r: httpx.Response(429, text="Too many requests"))
    )

    class _TimeoutProvider(BaseSearchProvider):
        provider_key = "arxiv"

        async def search(self, queries, max_results: int = 8) -> ProviderSearchOutcome:
            return ProviderSearchOutcome(
                provider_key="arxiv",
                query_used=queries.primary_query,
                status="timeout",
                results=[],
                error_detail="arXiv request timed out; gemini_api_key=SECRET_XYZ should be redacted",
                duration_ms=25,
            )

    cr_failed = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _r: httpx.Response(503, text="Service unavailable"))
    )

    mock_providers = {
        "openalex": OpenAlexSearchProvider(settings=cfg, http_client=oa_rate_limited),
        "crossref": CrossrefSearchProvider(settings=cfg, http_client=cr_failed),
        "arxiv": _TimeoutProvider(),
        "demo_patent_corpus": DemoPatentCorpusProvider(settings=cfg),
    }

    app.dependency_overrides[get_db] = lambda: db
    try:
        with (
            patch("app.services.search.standalone.get_settings", return_value=cfg),
            patch("app.services.search.manager.build_default_providers", return_value=mock_providers),
        ):
            client = TestClient(app)

            # Partial failure + rate-limit isolation: Demo Corpus still returns matching results!
            resp = client.get(
                "/api/v1/search?q=solar%20mppt&providers=openalex,crossref,arxiv,demo_patent_corpus",
                headers=headers,
            )
            assert resp.status_code == 200
            body = resp.json()
            statuses = {s["provider_key"]: s for s in body["provider_statuses"]}
            assert statuses["openalex"]["status"] == "rate_limited"
            assert statuses["crossref"]["status"] == "failed"
            assert statuses["arxiv"]["status"] == "timeout"
            assert statuses["demo_patent_corpus"]["status"] == "success"
            assert body["total"] >= 1
            assert "SECRET_XYZ" not in resp.text

            # Empty no-result query against Demo Corpus -> zero fabricated records
            empty_resp = client.get(
                "/api/v1/search?q=zzzznonexistenttoken9988&providers=demo_patent_corpus",
                headers=headers,
            )
            assert empty_resp.status_code == 200
            edata = empty_resp.json()
            assert edata["total"] == 0
            assert edata["results"] == []
            assert edata["provider_statuses"][0]["status"] == "empty"
    finally:
        app.dependency_overrides.clear()
