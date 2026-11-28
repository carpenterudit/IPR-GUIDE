"""Unit tests for M5 query generation, provider adapters, deduplication, ranking, and error isolation."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import httpx
import pytest

from app.core.config import Settings
from app.models.analysis import ExtractedFeature
from app.models.invention import Invention
from app.services.search.arxiv import ArxivSearchProvider
from app.services.search.base import (
    NormalizedSourceCandidate,
    clean_abstract_text,
    normalize_doi,
    sanitize_http_url,
)
from app.services.search.crossref import CrossrefSearchProvider
from app.services.search.demo_patents import DemoPatentCorpusProvider
from app.services.search.manager import deduplicate_sources, execute_discovery_search
from app.services.search.openalex import OpenAlexSearchProvider, reconstruct_openalex_abstract
from app.services.search.patentsview import PatentsViewSearchProvider
from app.services.search.query_generator import generate_search_queries
from app.services.search.ranking import rank_source_candidates


def _sample_invention_and_features():
    now = datetime.now(timezone.utc)
    inv = Invention(
        invention_id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        title="Dual-Frequency Capacitive Soil Moisture Probe",
        technical_field="AgriTech IoT",
        problem_statement="Single-frequency soil sensors suffer salinity drift in farm irrigation.",
        proposed_solution="A capacitive probe using dual excitation frequencies and LoRaWAN telemetry.",
        key_features=["Dual-frequency capacitive probe", "Solar LoRaWAN telemetry"],
        keywords=["soil moisture", "capacitive probe", "lorawan"],
        status="submitted",
        created_at=now,
        updated_at=now,
    )
    feats = [
        ExtractedFeature(
            feature_id=uuid.uuid4(),
            analysis_id=uuid.uuid4(),
            feature_code="F1",
            feature_name="Dual-Frequency Capacitive Probe",
            feature_text="Uses two excitation frequencies to compensate soil salinity.",
            feature_type="core_feature",
            confidence_score=0.9,
            extraction_method="ai",
        ),
        ExtractedFeature(
            feature_id=uuid.uuid4(),
            analysis_id=uuid.uuid4(),
            feature_code="F2",
            feature_name="LoRaWAN Telemetry Scheduler",
            feature_text="Transmits moisture measurements periodically over low-power LoRaWAN.",
            feature_type="core_feature",
            confidence_score=0.85,
            extraction_method="ai",
        ),
    ]
    return inv, feats


def test_query_generation_phrases_combos_synonyms_and_concepts() -> None:
    inv, feats = _sample_invention_and_features()
    queries = generate_search_queries(inv, extracted_features=feats, analysis_keywords=["soil", "lorawan"])

    assert queries.primary_query
    assert any('"Dual-Frequency Capacitive Soil Moisture Probe"' in q for q in queries.exact_phrase_queries)
    assert len(queries.keyword_combination_queries) >= 1
    assert len(queries.synonym_expanded_queries) >= 1
    assert any(
        term in " ".join(queries.synonym_expanded_queries).lower()
        for term in ("sensor", "electrode", "lpwan", "agricultural")
    )
    assert len(queries.technical_concept_queries) >= 1


def test_normalization_helpers_handle_missing_and_invalid_inputs() -> None:
    assert sanitize_http_url("https://openalex.org/W123") == "https://openalex.org/W123"
    assert sanitize_http_url("javascript:alert(1)") is None
    assert sanitize_http_url("not-a-url") is None
    assert sanitize_http_url(None) is None

    assert normalize_doi("https://doi.org/10.1000/XYZ") == "10.1000/xyz"
    assert normalize_doi(None) is None

    assert clean_abstract_text("<jats:p>Hello <b>world</b>.</jats:p>") == "Hello world."
    assert clean_abstract_text("   ") is None
    assert reconstruct_openalex_abstract({"hello": [0], "world": [1]}) == "hello world"
    assert reconstruct_openalex_abstract(None) is None


@pytest.mark.asyncio
async def test_openalex_provider_mocked_http_and_missing_metadata() -> None:
    inv, feats = _sample_invention_and_features()
    queries = generate_search_queries(inv, feats)

    def _handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "results": [
                    {
                        "id": "https://openalex.org/W111",
                        "title": "Capacitive Soil Sensing Study",
                        "doi": "https://doi.org/10.1234/SOIL.1",
                        "publication_date": "2023-05-10",
                        "abstract_inverted_index": {"Capacitive": [0], "soil": [1], "probe": [2]},
                        "authorships": [{"author": {"display_name": "A. Researcher"}}],
                        "primary_location": {"landing_page_url": "https://example.org/paper1"},
                    },
                    {
                        "id": "https://openalex.org/W222",
                        "title": "Minimal Metadata Paper",
                        "doi": None,
                        "publication_date": None,
                        "abstract_inverted_index": None,
                        "authorships": [],
                        "primary_location": {"landing_page_url": "ftp://invalid.local/bad"},
                    },
                ]
            },
        )

    cfg = Settings(enable_openalex=True)
    async with httpx.AsyncClient(transport=httpx.MockTransport(_handler)) as client:
        outcome = await OpenAlexSearchProvider(settings=cfg, http_client=client).search(queries, 5)

    assert outcome.status == "success"
    assert len(outcome.results) == 2
    assert outcome.results[0].abstract == "Capacitive soil probe"
    assert outcome.results[0].doi == "10.1234/soil.1"
    assert outcome.results[1].abstract is None
    assert outcome.results[1].authors == []
    assert outcome.results[1].original_url == "https://openalex.org/W222"


@pytest.mark.asyncio
async def test_crossref_and_arxiv_providers_mocked_http() -> None:
    inv, feats = _sample_invention_and_features()
    queries = generate_search_queries(inv, feats)

    def _crossref_handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "message": {
                    "items": [
                        {
                            "title": ["LoRaWAN Agricultural Telemetry Network"],
                            "DOI": "10.5555/AGRI.2",
                            "URL": "https://dx.doi.org/10.5555/AGRI.2",
                            "abstract": "<jats:p>Low-power LoRaWAN soil monitoring nodes.</jats:p>",
                            "author": [{"given": "Jane", "family": "Doe"}],
                            "published-print": {"date-parts": [[2024, 3, 15]]},
                            "type": "journal-article",
                        }
                    ]
                }
            },
        )

    arxiv_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
      <entry>
        <id>http://arxiv.org/abs/2401.01234v1</id>
        <published>2024-01-05T00:00:00Z</published>
        <title>Solar Soil Moisture Probe Calibration</title>
        <summary>Dual frequency dielectric calibration for capacitive probes.</summary>
        <author><name>R. Scientist</name></author>
        <arxiv:doi>10.48550/arXiv.2401.01234</arxiv:doi>
      </entry>
    </feed>"""

    def _arxiv_handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=arxiv_xml)

    cfg = Settings()
    async with httpx.AsyncClient(transport=httpx.MockTransport(_crossref_handler)) as cr_client:
        cr_out = await CrossrefSearchProvider(settings=cfg, http_client=cr_client).search(queries, 5)
    async with httpx.AsyncClient(transport=httpx.MockTransport(_arxiv_handler)) as ax_client:
        ax_out = await ArxivSearchProvider(settings=cfg, http_client=ax_client).search(queries, 5)

    assert cr_out.status == "success"
    assert cr_out.results[0].abstract == "Low-power LoRaWAN soil monitoring nodes."
    assert cr_out.results[0].publication_date == "2024-03-15"
    assert cr_out.results[0].authors == ["Jane Doe"]

    assert ax_out.status == "success"
    assert ax_out.results[0].source_type == "preprint"
    assert ax_out.results[0].publication_number == "arXiv:2401.01234v1"
    assert ax_out.results[0].doi == "10.48550/arxiv.2401.01234"


@pytest.mark.asyncio
async def test_demo_corpus_and_optional_patentsview_skipped() -> None:
    inv, feats = _sample_invention_and_features()
    queries = generate_search_queries(inv, feats)
    cfg = Settings(enable_patentsview=False)

    demo_out = await DemoPatentCorpusProvider(settings=cfg).search(queries, 5)
    assert demo_out.status == "success"
    assert demo_out.results[0].is_demo_data is True
    assert "DEMO-US11422104B2" in [r.publication_number for r in demo_out.results]

    pv_out = await PatentsViewSearchProvider(settings=cfg).search(queries, 5)
    assert pv_out.status == "skipped"


@pytest.mark.asyncio
async def test_timeout_rate_limit_and_provider_error_isolation() -> None:
    inv, feats = _sample_invention_and_features()
    queries = generate_search_queries(inv, feats)
    cfg = Settings(search_max_retries=1)

    def _timeout_handler(_req: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("Timeout")

    rate_limit_attempts = {"n": 0}

    def _429_handler(_req: httpx.Request) -> httpx.Response:
        rate_limit_attempts["n"] += 1
        return httpx.Response(429, headers={"Retry-After": "0.01"})

    async with (
        httpx.AsyncClient(transport=httpx.MockTransport(_timeout_handler)) as t_client,
        httpx.AsyncClient(transport=httpx.MockTransport(_429_handler)) as rl_client,
    ):
        providers = {
            "openalex": OpenAlexSearchProvider(settings=cfg, http_client=t_client),
            "crossref": CrossrefSearchProvider(settings=cfg, http_client=rl_client),
            "demo_patent_corpus": DemoPatentCorpusProvider(settings=cfg),
        }
        outcomes, results = await execute_discovery_search(
            queries=queries,
            selected_providers=["openalex", "crossref", "demo_patent_corpus"],
            settings=cfg,
            providers_override=providers,
        )

    statuses = {o.provider_key: o.status for o in outcomes}
    assert statuses["openalex"] == "timeout"
    assert statuses["crossref"] == "rate_limited"
    assert statuses["demo_patent_corpus"] == "success"
    assert rate_limit_attempts["n"] == 2
    assert len(results) >= 1  # Demo corpus still returned results despite 2 external failures


def test_deduplication_and_explainable_relevance_ranking() -> None:
    inv, feats = _sample_invention_and_features()
    queries = generate_search_queries(inv, feats)

    c1 = NormalizedSourceCandidate(
        source_provider="openalex",
        source_type="research_paper",
        title="Dual-Frequency Capacitive Soil Moisture Probe Telemetry",
        abstract=None,  # Missing abstract enriched from duplicate DOI
        authors=[],
        publication_date="2023",
        doi="10.1000/dup.1",
        external_id="W1",
        publication_number="10.1000/dup.1",
        original_url="https://example.org/1",
    )
    c2 = NormalizedSourceCandidate(
        source_provider="crossref",
        source_type="research_paper",
        title="Dual-Frequency Capacitive Soil Moisture Probe Telemetry",
        abstract="Uses dual excitation frequencies on a capacitive soil probe with LoRaWAN.",
        authors=["A. Author"],
        publication_date="2023-06-01",
        doi="10.1000/dup.1",
        external_id="10.1000/dup.1",
        publication_number="10.1000/dup.1",
        original_url="https://doi.org/10.1000/dup.1",
    )
    c3 = NormalizedSourceCandidate(
        source_provider="arxiv",
        source_type="preprint",
        title="Quantum Topological Graph Theory",
        abstract="Pure mathematics paper on algebraic knot invariants.",
        authors=["M. Theorist"],
        publication_date="2020-01-01",
        doi=None,
        external_id="2001.00001",
        publication_number="arXiv:2001.00001",
        original_url="https://arxiv.org/abs/2001.00001",
    )

    deduped = deduplicate_sources([c1, c2, c3])
    assert len(deduped) == 2
    assert deduped[0].abstract is not None  # Enriched from c2

    ranked = rank_source_candidates(
        invention=inv,
        candidates=deduped,
        queries=queries,
        extracted_features=feats,
        analysis_keywords=["soil", "capacitive", "lorawan"],
    )
    assert len(ranked) == 2
    assert ranked[0].candidate.title.startswith("Dual-Frequency")
    assert ranked[0].relevance_score > ranked[1].relevance_score
    assert len(ranked[0].matched_features) >= 1
    assert "Algorithmic estimate" in ranked[0].score_explanation
