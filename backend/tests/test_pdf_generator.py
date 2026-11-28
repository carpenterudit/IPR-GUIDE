"""Unit tests for ReportLab PDF generation, edge cases, multi-page chrome, and disclaimers (M7)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import fitz  # PyMuPDF for reading & asserting rendered PDF pages/text

from app.models.analysis import (
    Analysis,
    Comparison,
    DocumentationGap,
    ExtractedFeature,
    Recommendation,
    SourceDocument,
)
from app.models.invention import Invention
from app.models.system import AnalysisSourceRun, InventionSearchRun
from app.schemas.report import GenerateReportRequest, ReportSectionAvailability
from app.services.report.pdf_generator import generate_report_pdf_bytes
from app.services.report.report_data_service import ReportDataBundle, ReportSourceEntry
from app.services.report.report_helpers import sanitize_safe_http_url, wrap_long_url_html


def _build_full_bundle(
    *,
    description: str | None = "Full engineering details describing dielectric permittivity calibration.",
    with_analysis: bool = True,
    with_discovery: bool = True,
    with_comparisons: bool = True,
    with_gaps: bool = True,
    with_recs: bool = True,
    source_count: int = 2,
    long_url: str | None = None,
) -> ReportDataBundle:
    now = datetime.now(timezone.utc)
    uid = uuid.uuid4()
    inv_id = uuid.uuid4()
    inv = Invention(
        invention_id=inv_id,
        user_id=uid,
        title="Capacitive Probe <α/β> & 25°C Calibration — Résumé",
        technical_field="AgriTech IoT",
        problem_statement="Saline soil corrodes bare resistive electrodes and causes sensor drift.",
        proposed_solution="Gold-plated capacitive electrodes with LoRaWAN duty-cycled telemetry.",
        description=description,
        key_features=["Gold-plated capacitive probe", "LoRaWAN adaptive sleep timer"],
        advantages="Extends sensor battery lifetime above 3 years.",
        existing_technology="Conventional resistive probes.",
        keywords=["capacitive", "soil moisture", "lorawan"],
        status="submitted",
        documents=[],
        created_at=now,
        updated_at=now,
    )

    analysis = None
    features: list[ExtractedFeature] = []
    if with_analysis:
        aid = uuid.uuid4()
        analysis = Analysis(
            analysis_id=aid,
            invention_id=inv_id,
            status="completed",
            current_stage="completed",
            progress_percent=100,
            extraction_method="deterministic",
            is_fallback=True,
            llm_provider_used="deterministic",
            ai_summary="Preliminary technical summary covering capacitive dielectric sensing.",
            completeness_score=78,
            warnings=["Tested deterministic summary warning."],
            structured_extraction={
                "components_and_functions": [
                    {"component_name": "Capacitive Electrode", "function": "Measures permittivity"},
                    {"component_name": "LoRaWAN Node", "function": "Transmits moisture telemetry"},
                ]
            },
            created_at=now,
        )
        features = [
            ExtractedFeature(
                feature_id=uuid.uuid4(),
                analysis_id=aid,
                feature_code="F1",
                feature_name="Gold-Plated Capacitive Electrodes",
                feature_text="Resists corrosion in high-salinity soils.",
                feature_type="core_feature",
                evidence_text="Gold-plated capacitive electrodes",
                source_reference="Invention Form",
                confidence_score=0.88,
                extraction_method="deterministic",
                importance="high",
            )
        ]

    search_run = None
    provider_runs: list[AnalysisSourceRun] = []
    sources: list[ReportSourceEntry] = []
    if with_discovery or with_comparisons:
        sr_id = uuid.uuid4()
        if with_discovery:
            search_run = InventionSearchRun(
                search_run_id=sr_id,
                invention_id=inv_id,
                status="completed",
                generated_queries={
                    "primary_query": "capacitive soil moisture lorawan",
                    "keyword_combination_queries": ["capacitive AND lorawan"],
                },
                total_sources_found=source_count,
                completed_at=now,
                created_at=now,
            )
            provider_runs = [
                AnalysisSourceRun(
                    run_id=uuid.uuid4(),
                    search_run_id=sr_id,
                    provider_key="openalex",
                    query_used="capacitive soil moisture",
                    status="success",
                    results_count=source_count,
                )
            ]
        for i in range(1, source_count + 1):
            src_url = (
                long_url
                if (i == 1 and long_url is not None)
                else f"https://example.org/papers/record-{i}"
            )
            sources.append(
                ReportSourceEntry(
                    source_id=uuid.uuid4(),
                    provider="openalex" if i % 2 == 1 else "demo_patent_corpus",
                    source_type="research_paper" if i % 2 == 1 else "patent",
                    title=f"Prior Art Study #{i} on Capacitive Dielectric Sensing Over LPWAN",
                    authors=[f"Author {i}A", f"Author {i}B"],
                    publication_date="2024-02-15",
                    doi=f"10.1000/test.{i}" if i % 2 == 1 else None,
                    publication_number=f"US-DEMO-{100 + i}" if i % 2 == 0 else None,
                    source_url=src_url,
                    abstract="Dielectric capacitive probe measured at 915 MHz over LoRaWAN.",
                    is_demo_data=(i % 2 == 0),
                    rank_order=i,
                    relevance_percent=max(20, 85 - i * 2),
                    relevance_band="High" if i == 1 else "Moderate",
                    score_explanation="Matched F1 capacitive sensing terms.",
                )
            )

    comparisons: list[Comparison] = []
    if with_comparisons and sources:
        s0 = sources[0]
        src_doc = SourceDocument(
            source_id=s0.source_id,
            source_provider=s0.provider,
            source_type=s0.source_type,
            title=s0.title,
            abstract=s0.abstract,
            doi=s0.doi,
            source_url=s0.source_url,
            is_demo_data=s0.is_demo_data,
        )
        comp = Comparison(
            comparison_id=uuid.uuid4(),
            invention_id=inv_id,
            source_id=s0.source_id,
            rank_order=1,
            semantic_score=0.64,
            model_estimate_percent=64,
            similarity_band="High",
            comparison_method="tfidf_cosine",
            provider_used="deterministic_tfidf",
            confidence_indicator="high",
            findings="Strong lexical overlap around capacitive dielectric soil sensing.",
            matched_features=[
                {
                    "feature_code": "F1",
                    "feature_name": "Gold-Plated Capacitive Electrodes",
                    "similarity_score": 0.58,
                    "overlap_status": "similar",
                    "explanation": "Shared capacitive electrode terms.",
                    "source_evidence": "Dielectric capacitive probe measured at 915 MHz",
                }
            ],
            differences=["Adaptive duty-cycle threshold not detailed in reference abstract."],
            created_at=now,
        )
        comp.source_document = src_doc
        comparisons.append(comp)

    gaps: list[DocumentationGap] = []
    if with_gaps:
        gaps.append(
            DocumentationGap(
                gap_id=uuid.uuid4(),
                invention_id=inv_id,
                category="missing_implementation_detail",
                title="Specify Operating Excitation Frequency",
                description="Excitation frequency and dielectric sweep tolerances are missing.",
                severity="high",
                related_feature="F1",
                evidence_or_reason="No MHz/kHz frequency specified in submission.",
                suggested_clarification_question="What AC excitation frequency drives the probe?",
                detection_method="deterministic",
                provider_used="deterministic_rubric",
            )
        )

    recs: list[Recommendation] = []
    if with_recs:
        recs.append(
            Recommendation(
                recommendation_id=uuid.uuid4(),
                invention_id=inv_id,
                recommendation_type="add_technical_details",
                title="Document Calibration Curve Across Salinity Ranges",
                description="Add experimental permittivity curves across saline test soils.",
                priority="high",
                related_feature="F1",
                grounded_in_sources=["openalex:10.1000/test.1"],
                detection_method="deterministic",
                is_ai_generated=False,
                provider_used="deterministic_rubric",
            )
        )

    return ReportDataBundle(
        report_id=uuid.uuid4(),
        report_version=1,
        report_title="IPR Preliminary Research Report — Capacitive Probe",
        confidentiality_label="Confidential — Preliminary Research Draft",
        generated_at=now,
        owner_name="Test Inventor",
        owner_email="inventor@example.edu",
        owner_organization="Minor Research Lab",
        invention=inv,
        documents=[],
        analysis=analysis,
        extracted_features=features,
        search_run=search_run,
        provider_runs=provider_runs,
        sources=sources,
        comparisons=comparisons,
        gaps=gaps,
        recommendations=recs,
        availability=ReportSectionAvailability(
            invention_details=True,
            documents_count=0,
            ai_feature_analysis=with_analysis,
            prior_art_discovery=with_discovery,
            similarity_comparison=with_comparisons,
            technical_gaps=with_gaps,
            recommendations=with_recs,
        ),
        input_signature="test-sig",
        options=GenerateReportRequest(),
    )


def test_full_pdf_contains_all_sections_disclaimers_unicode_and_page_numbers() -> None:
    bundle = _build_full_bundle()
    artifact = generate_report_pdf_bytes(bundle)

    assert artifact.pdf_bytes.startswith(b"%PDF-")
    assert artifact.file_size_bytes == len(artifact.pdf_bytes)
    assert artifact.page_count >= 2

    with fitz.open(stream=artifact.pdf_bytes, filetype="pdf") as pdf:
        assert pdf.page_count == artifact.page_count
        full_text = "\n".join(page.get_text("text") for page in pdf)

    # Required sections A-K & disclaimers verified in rendered PDF text
    assert "IPR GUIDE" in full_text
    assert "B. Executive Summary" in full_text
    assert "C. Invention Details" in full_text
    assert "D. AI / NLP Technical Feature Analysis" in full_text
    assert "E. Prior-Art Discovery Results" in full_text
    assert "F. Semantic Similarity & Feature Comparison" in full_text
    assert "G. Technical Documentation Gaps" in full_text
    assert "H. Practical Documentation & Research Recommendations" in full_text
    assert "I. Methodology, Provenance & Limitations" in full_text
    assert "J. Verified Source References" in full_text
    assert "K. Legal Disclaimer & Intended Use" in full_text
    assert "Model / Algorithmic Similarity Estimate" in full_text
    assert "Not a Legal Determination" in full_text
    assert "Do NOT" in full_text or "does NOT" in full_text
    assert "freedom-to-operate" in full_text.lower()
    assert f"Page 1 of {artifact.page_count}" in full_text
    assert f"Page {artifact.page_count} of {artifact.page_count}" in full_text
    # Unicode & XML-escaped symbols preserved safely
    assert "25°C" in full_text


def test_pdf_handles_missing_stages_and_empty_description_without_fabrication() -> None:
    bundle = _build_full_bundle(
        description=None,
        with_analysis=False,
        with_discovery=False,
        with_comparisons=False,
        with_gaps=False,
        with_recs=False,
        source_count=0,
    )
    artifact = generate_report_pdf_bytes(bundle)
    assert artifact.pdf_bytes.startswith(b"%PDF-")
    with fitz.open(stream=artifact.pdf_bytes, filetype="pdf") as pdf:
        text = "\n".join(page.get_text("text") for page in pdf)

    assert "AI Feature Analysis Not Performed" in text
    assert "Prior-Art Discovery Not Performed" in text
    assert "Similarity comparison has not been performed yet" in text
    assert "No documentation gaps recorded" in text
    assert "No external or demo reference documents were retrieved" in text


def test_pdf_handles_long_descriptions_large_sources_and_long_unsafe_urls() -> None:
    very_long_desc = (
        "Electrochemical sensor calibration pipeline with temperature compensation. " * 220
    )
    long_safe_url = "https://openalex.org/works/" + ("very-long-segment-" * 14) + "W99999"
    bundle = _build_full_bundle(
        description=very_long_desc,
        source_count=24,
        long_url=long_safe_url,
    )
    artifact = generate_report_pdf_bytes(bundle)
    assert artifact.pdf_bytes.startswith(b"%PDF-")
    assert artifact.page_count >= 4

    # Unsafe javascript URLs rejected before link rendering
    assert sanitize_safe_http_url("javascript:alert(1)") is None
    assert "Not available" in wrap_long_url_html("javascript:alert(1)")
    assert "<link href=" in wrap_long_url_html(long_safe_url)
