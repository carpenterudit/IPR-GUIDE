"""Unit and mocked-provider tests for M6 TF-IDF, embeddings, grounding, and gap detection."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

import httpx
import pytest

from app.core.config import Settings
from app.models.analysis import Analysis, ExtractedFeature, SourceDocument
from app.models.invention import Invention
from app.services.similarity.comparator import compare_invention_against_sources
from app.services.similarity.embeddings import (
    GeminiEmbeddingProvider,
    compute_source_embedding_similarities,
    cosine_similarity_dense,
)
from app.services.similarity.gap_detector import detect_technical_gaps_and_recommendations
from app.services.similarity.gemini_comparator import run_gemini_source_comparison
from app.services.similarity.tfidf import TfidfVectorizerIndex


def _sample_invention(with_minimal_fields: bool = False) -> Invention:
    uid = uuid.uuid4()
    if with_minimal_fields:
        return Invention(
            invention_id=uuid.uuid4(),
            user_id=uid,
            title="Smart Widget",
            problem_statement=None,
            proposed_solution=None,
            description=None,
            key_features=[],
            keywords=[],
            status="draft",
        )
    return Invention(
        invention_id=uuid.uuid4(),
        user_id=uid,
        title="Capacitive Soil Moisture Probe with LoRaWAN Adaptive Sleep",
        technical_field="Precision Agriculture IoT",
        problem_statement=(
            "Existing resistive soil sensors corrode rapidly under salinity and consume excessive battery power."
        ),
        proposed_solution=(
            "Gold-plated capacitive interdigitated electrodes coupled with an adaptive sleep LoRaWAN microcontroller."
        ),
        description=(
            "A waterproof capacitive soil probe measures dielectric permittivity and enters deep sleep "
            "between 915 MHz LoRaWAN bursts when soil moisture stabilizes."
        ),
        key_features=[
            "Gold-plated capacitive dielectric electrodes resisting galvanic corrosion",
            "Adaptive LoRaWAN transmission duty cycle reducing power consumption",
        ],
        advantages="Extends field battery lifetime beyond 3 years without recalibration.",
        keywords=["capacitive sensor", "soil moisture", "lorawan", "dielectric"],
        status="submitted",
    )


def _sample_source(
    title: str,
    abstract: str | None,
    provider: str = "openalex",
    source_id: uuid.UUID | None = None,
) -> SourceDocument:
    return SourceDocument(
        source_id=source_id or uuid.uuid4(),
        source_provider=provider,
        source_type="research_paper",
        external_id=str(uuid.uuid4())[:8],
        doi="10.1000/test-doi",
        title=title,
        abstract=abstract,
        authors_or_assignees=["A. Researcher"],
        publication_date="2024",
        source_url="https://example.org/paper",
        is_demo_data=False,
        retrieved_at=datetime.now(timezone.utc),
    )


def test_tfidf_cosine_ranking_and_empty_text_handling() -> None:
    docs = [
        "capacitive soil moisture sensor dielectric electrodes lorawan duty cycle",
        "blockchain consensus ledger proof of stake distributed shards",
        "capacitive dielectric soil probe telemetry over lpwan",
    ]
    idx = TfidfVectorizerIndex(docs)
    high = idx.cosine_similarity(docs[0], docs[2])
    low = idx.cosine_similarity(docs[0], docs[1])
    empty = idx.cosine_similarity("", docs[0])
    tiny = idx.cosine_similarity("a b", docs[0])

    assert high.score > low.score
    assert high.score > 0.25
    assert low.score == 0.0
    assert "capacitive" in high.shared_terms or "soil" in high.shared_terms
    assert empty.score == 0.0 and empty.sufficient_input is False
    assert tiny.score == 0.0 and tiny.sufficient_input is False


@pytest.mark.asyncio
async def test_mocked_gemini_embedding_provider_and_dimension_validation() -> None:
    cfg = Settings(
        database_url="postgresql+psycopg://u:p@127.0.0.1:5432/db",
        embedding_provider="gemini",
        gemini_api_key="test-key-not-secret",
        gemini_embedding_model="text-embedding-004",
        expected_embedding_dim=3,
    )

    def _ok_handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["x-goog-api-key"] == "test-key-not-secret"
        return httpx.Response(
            200,
            json={
                "embeddings": [
                    {"values": [1.0, 0.0, 0.0]},
                    {"values": [0.8, 0.6, 0.0]},
                    {"values": [0.0, 1.0, 0.0]},
                ]
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(_ok_handler)) as client:
        outcome = await compute_source_embedding_similarities(
            invention_text="capacitive soil moisture sensor",
            source_texts_by_id={"s1": "similar soil sensor", "s2": "unrelated blockchain"},
            settings=cfg,
            http_client=client,
        )

    assert outcome.is_fallback is False
    assert outcome.provider_used == "gemini_embedding"
    assert outcome.dimensions == 3
    assert outcome.similarities["s1"] == pytest.approx(0.8, abs=1e-4)
    assert outcome.similarities["s2"] == pytest.approx(0.0, abs=1e-4)

    # Invalid embedding dimension triggers safe deterministic fallback
    def _bad_dim_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "embeddings": [
                    {"values": [1.0, 0.0]},  # wrong dim != 3
                    {"values": [0.8, 0.6]},
                ]
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(_bad_dim_handler)) as client:
        bad_outcome = await compute_source_embedding_similarities(
            invention_text="capacitive soil moisture sensor",
            source_texts_by_id={"s1": "similar soil sensor"},
            settings=cfg,
            http_client=client,
        )
    assert bad_outcome.is_fallback is True
    assert bad_outcome.similarities == {}
    assert any("dimension mismatch" in w.lower() for w in bad_outcome.warnings)


@pytest.mark.asyncio
async def test_embedding_timeout_unavailable_and_malformed_fallback() -> None:
    cfg = Settings(
        database_url="postgresql+psycopg://u:p@127.0.0.1:5432/db",
        embedding_provider="gemini",
        gemini_api_key="test-key",
    )

    def _timeout_handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("simulated timeout")

    async with httpx.AsyncClient(transport=httpx.MockTransport(_timeout_handler)) as client:
        res_timeout = await compute_source_embedding_similarities(
            invention_text="soil sensor",
            source_texts_by_id={"s1": "soil probe"},
            settings=cfg,
            http_client=client,
        )
    assert res_timeout.is_fallback is True
    assert any("tf-idf" in w.lower() for w in res_timeout.warnings)

    # Missing API key -> unavailable provider fallback
    cfg_nokey = Settings(
        database_url="postgresql+psycopg://u:p@127.0.0.1:5432/db",
        embedding_provider="gemini",
        gemini_api_key="",
    )
    res_nokey = await compute_source_embedding_similarities(
        invention_text="soil sensor",
        source_texts_by_id={"s1": "soil probe"},
        settings=cfg_nokey,
    )
    assert res_nokey.is_fallback is True

    # Non-finite cosine validation guard
    with pytest.raises(Exception):
        cosine_similarity_dense([float("nan"), 1.0], [1.0, 1.0])


@pytest.mark.asyncio
async def test_comparator_handles_duplicates_empty_abstracts_and_missing_features() -> None:
    inv = _sample_invention(with_minimal_fields=True)
    dup_id = uuid.uuid4()
    s_dup_1 = _sample_source("Capacitive Probe Study", "Measures soil dielectric permittivity.", source_id=dup_id)
    s_dup_2 = _sample_source("Capacitive Probe Study", "Duplicate copy.", source_id=dup_id)
    s_empty_abs = _sample_source("Title Only Reference Without Abstract", abstract=None)

    cfg = Settings(
        database_url="postgresql+psycopg://u:p@127.0.0.1:5432/db",
        embedding_provider="none",
        enable_gemini_semantic_comparison=False,
    )
    out = await compare_invention_against_sources(
        invention=inv,
        sources=[s_dup_1, s_dup_2, s_empty_abs],
        analysis=None,
        settings=cfg,
        use_embeddings=False,
        use_gemini=True,  # disabled in settings -> warning + deterministic
    )

    assert len(out.comparisons) == 2  # duplicate source deduplicated
    assert any("insufficient" in w.lower() for w in out.warnings)
    assert any("disabled" in w.lower() for w in out.warnings)
    empty_comp = next(c for c in out.comparisons if c.source.source_id == s_empty_abs.source_id)
    assert empty_comp.confidence_indicator == "low"


@pytest.mark.asyncio
async def test_gemini_comparison_strips_fabricated_evidence_and_handles_malformed_json() -> None:
    cfg = Settings(
        database_url="postgresql+psycopg://u:p@127.0.0.1:5432/db",
        gemini_api_key="test-key",
        enable_gemini_semantic_comparison=True,
    )

    def _fabricated_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": json.dumps(
                                        {
                                            "narrative_explanation": "Both discuss capacitive moisture sensing in soil.",
                                            "overlapping_concepts": ["capacitive sensing"],
                                            "differing_aspects": ["Adaptive sleep timing not shown"],
                                            "further_investigation": ["Review full circuit schematic"],
                                            "source_evidence_quotes": [
                                                "Capacitive electrodes measure soil dielectric permittivity.",
                                                "Quantum photonic superconductor array fabricated by Acme Corp.",
                                            ],
                                        }
                                    )
                                }
                            ]
                        }
                    }
                ]
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(_fabricated_handler)) as client:
        res = await run_gemini_source_comparison(
            invention_summary_text="Capacitive soil moisture sensor with LoRaWAN",
            source_title="Low-Power Dielectric Soil Probe",
            source_abstract="Capacitive electrodes measure soil dielectric permittivity accurately.",
            settings=cfg,
            http_client=client,
        )

    assert res.payload is not None
    assert res.stripped_ungrounded_count == 1
    assert res.verified_quotes == ["Capacitive electrodes measure soil dielectric permittivity."]
    assert not any("Quantum photonic" in q for q in res.verified_quotes)

    # Malformed Gemini JSON -> clean fallback warning
    def _malformed_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"candidates": [{"content": {"parts": [{"text": "not valid json {{{"}]}}]},
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(_malformed_handler)) as client:
        bad = await run_gemini_source_comparison(
            invention_summary_text="Capacitive soil probe",
            source_title="Probe paper",
            source_abstract="Capacitive probe.",
            settings=cfg,
            http_client=client,
        )
    assert bad.payload is None
    assert any("malformed" in w.lower() for w in bad.warnings)


@pytest.mark.asyncio
async def test_gap_detection_and_recommendations_never_claim_non_novelty() -> None:
    inv = _sample_invention(with_minimal_fields=True)
    analysis = Analysis(
        analysis_id=uuid.uuid4(),
        invention_id=inv.invention_id,
        status="completed",
        current_stage="completed",
        progress_percent=100,
        structured_extraction={
            "working_mechanism": "Not explicitly detailed in submission.",
            "components_and_functions": [
                {"component_name": "Probe", "function": "Reads moisture"},
                {"component_name": "Radio", "function": "Sends packet"},
            ],
            "component_relationships": [],
            "missing_or_unclear_info": ["Battery voltage threshold is unspecified."],
        },
        extracted_features=[
            ExtractedFeature(
                feature_id=uuid.uuid4(),
                analysis_id=uuid.uuid4(),
                feature_code="F1",
                feature_name="Probe",
                feature_text="Short text",
                feature_type="component",
                evidence_text=None,
                confidence_score=0.7,
                extraction_method="deterministic",
                importance="high",
            )
        ],
    )
    src = _sample_source(
        "Smart Widget Capacitive Probe",
        "Smart Widget uses a capacitive probe.",
    )
    cfg = Settings(
        database_url="postgresql+psycopg://u:p@127.0.0.1:5432/db",
        embedding_provider="none",
    )
    comp_out = await compare_invention_against_sources(
        invention=inv,
        sources=[src],
        analysis=analysis,
        settings=cfg,
        use_embeddings=False,
    )
    gap_out = await detect_technical_gaps_and_recommendations(
        profile=comp_out.profile,
        completed_docs=[],
        comparisons=comp_out.comparisons,
        settings=cfg,
        use_gemini=False,
    )

    categories = {g.category for g in gap_out.gaps}
    assert "problem_definition" in categories
    assert "incomplete_working_mechanism" in categories
    assert "unclear_component_relationship" in categories
    assert "missing_implementation_detail" in categories
    assert len(gap_out.recommendations) >= len(gap_out.gaps)
    for rec in gap_out.recommendations:
        assert rec.is_ai_generated is False
        assert rec.detection_method == "deterministic"
    for gap in gap_out.gaps:
        assert "not novel" not in gap.description.lower() or "does not" in gap.description.lower()
