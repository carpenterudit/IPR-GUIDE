"""Collects and normalizes actual saved M1-M6 project data for PDF reporting (M7)."""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import Settings, get_settings
from app.models.analysis import (
    Analysis,
    Comparison,
    DocumentationGap,
    ExtractedFeature,
    Recommendation,
)
from app.models.invention import Document, Invention
from app.models.system import AnalysisSourceRun, InventionSearchRun, InventionSourceMatch
from app.models.user import User
from app.schemas.comparison import SIMILARITY_SCORE_DISCLAIMER
from app.schemas.report import (
    REPORT_LEGAL_DISCLAIMER,
    GenerateReportRequest,
    ReportSectionAvailability,
)
from app.services.search.base import sanitize_http_url


@dataclass(frozen=True)
class ReportSourceEntry:
    """Verified source record plus optional discovery relevance explanation."""

    source_id: uuid.UUID
    provider: str
    source_type: str
    title: str
    authors: list[str]
    publication_date: str | None
    doi: str | None
    publication_number: str | None
    source_url: str | None
    abstract: str | None
    is_demo_data: bool
    rank_order: int | None = None
    relevance_percent: int | None = None
    relevance_band: str | None = None
    score_explanation: str | None = None


@dataclass
class ReportDataBundle:
    """Immutable snapshot of actual saved M1-M6 entities prepared for PDF rendering."""

    report_id: uuid.UUID
    report_version: int
    report_title: str
    confidentiality_label: str
    generated_at: datetime
    owner_name: str
    owner_email: str
    owner_organization: str | None
    invention: Invention
    documents: list[Document]
    analysis: Analysis | None
    extracted_features: list[ExtractedFeature]
    search_run: InventionSearchRun | None
    provider_runs: list[AnalysisSourceRun]
    sources: list[ReportSourceEntry]
    comparisons: list[Comparison]
    gaps: list[DocumentationGap]
    recommendations: list[Recommendation]
    availability: ReportSectionAvailability
    input_signature: str
    options: GenerateReportRequest
    snapshot_dict: dict[str, Any] = field(default_factory=dict)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def build_report_data_bundle(
    db: Session,
    invention: Invention,
    owner: User,
    report_id: uuid.UUID,
    report_version: int,
    options: GenerateReportRequest,
    settings: Settings | None = None,
    analysis_override: Analysis | None = None,
) -> ReportDataBundle:
    """Load saved M3-M6 records for the invention strictly without fabricating missing steps."""
    cfg = settings or get_settings()
    max_sources = min(options.max_sources, cfg.report_max_sources)
    generated_at = _utcnow()

    documents = sorted(
        list(invention.documents or []),
        key=lambda d: str(d.document_id),
    )

    if analysis_override is not None:
        latest_analysis = analysis_override
    else:
        latest_analysis = db.execute(
            select(Analysis)
            .options(selectinload(Analysis.extracted_features))
            .where(
                Analysis.invention_id == invention.invention_id,
                Analysis.status == "completed",
            )
            .order_by(Analysis.created_at.desc())
            .limit(1)
        ).scalar_one_or_none()

    features: list[ExtractedFeature] = []
    if latest_analysis is not None:
        features = sorted(
            list(latest_analysis.extracted_features or []),
            key=lambda f: (
                int(f.feature_code[1:])
                if f.feature_code.startswith("F") and f.feature_code[1:].isdigit()
                else 999,
                str(f.feature_id),
            ),
        )

    latest_search_run = db.execute(
        select(InventionSearchRun)
        .options(
            selectinload(InventionSearchRun.provider_runs),
            selectinload(InventionSearchRun.source_matches).selectinload(
                InventionSourceMatch.source_document
            ),
        )
        .where(InventionSearchRun.invention_id == invention.invention_id)
        .order_by(InventionSearchRun.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()

    provider_runs: list[AnalysisSourceRun] = []
    source_entries: list[ReportSourceEntry] = []
    seen_source_ids: set[uuid.UUID] = set()

    if latest_search_run is not None:
        provider_runs = list(latest_search_run.provider_runs or [])
        ordered_matches = sorted(
            list(latest_search_run.source_matches or []),
            key=lambda m: m.rank_order,
        )
        for m in ordered_matches:
            src = m.source_document
            if src is None or src.source_id in seen_source_ids:
                continue
            seen_source_ids.add(src.source_id)
            source_entries.append(
                ReportSourceEntry(
                    source_id=src.source_id,
                    provider=src.source_provider,
                    source_type=src.source_type,
                    title=src.title,
                    authors=list(src.authors_or_assignees or []),
                    publication_date=src.publication_date,
                    doi=src.doi,
                    publication_number=src.publication_number,
                    source_url=src.source_url,
                    abstract=src.abstract,
                    is_demo_data=bool(src.is_demo_data),
                    rank_order=m.rank_order,
                    relevance_percent=m.relevance_percent,
                    relevance_band=m.relevance_band,
                    score_explanation=m.score_explanation,
                )
            )
            if len(source_entries) >= max_sources:
                break

    all_comparisons = db.execute(
        select(Comparison)
        .options(selectinload(Comparison.source_document))
        .where(Comparison.invention_id == invention.invention_id)
        .order_by(Comparison.created_at.desc(), Comparison.rank_order.asc())
    ).scalars().all()

    # Keep the latest comparison batch (matching newest input_signature/timestamp) cleanly bounded
    comparisons: list[Comparison] = []
    if all_comparisons:
        target_sig = all_comparisons[0].input_signature
        if target_sig:
            comparisons = [c for c in all_comparisons if c.input_signature == target_sig]
        else:
            comparisons = list(all_comparisons)
        comparisons = sorted(comparisons, key=lambda c: c.rank_order)[:max_sources]
        # Ensure any compared source missing from search_run still appears in references
        for c in comparisons:
            src = c.source_document
            if src is not None and src.source_id not in seen_source_ids and len(source_entries) < max_sources:
                seen_source_ids.add(src.source_id)
                source_entries.append(
                    ReportSourceEntry(
                        source_id=src.source_id,
                        provider=src.source_provider,
                        source_type=src.source_type,
                        title=src.title,
                        authors=list(src.authors_or_assignees or []),
                        publication_date=src.publication_date,
                        doi=src.doi,
                        publication_number=src.publication_number,
                        source_url=src.source_url,
                        abstract=src.abstract,
                        is_demo_data=bool(src.is_demo_data),
                    )
                )

    sev_order = {"high": 0, "medium": 1, "low": 2}
    gaps = sorted(
        db.execute(
            select(DocumentationGap)
            .where(DocumentationGap.invention_id == invention.invention_id)
            .order_by(DocumentationGap.created_at.desc())
        ).scalars().all(),
        key=lambda g: (sev_order.get(g.severity, 3), g.title),
    )

    recommendations = sorted(
        db.execute(
            select(Recommendation)
            .where(Recommendation.invention_id == invention.invention_id)
            .order_by(Recommendation.created_at.desc())
        ).scalars().all(),
        key=lambda r: (sev_order.get(r.priority, 3), r.title),
    )

    availability = ReportSectionAvailability(
        invention_details=True,
        documents_count=len(documents),
        ai_feature_analysis=latest_analysis is not None,
        prior_art_discovery=latest_search_run is not None,
        similarity_comparison=len(comparisons) > 0,
        technical_gaps=len(gaps) > 0,
        recommendations=len(recommendations) > 0,
    )

    sig_payload = json.dumps(
        {
            "invention_id": str(invention.invention_id),
            "invention_updated": invention.updated_at.isoformat() if invention.updated_at else "",
            "title": invention.title,
            "problem": invention.problem_statement or "",
            "solution": invention.proposed_solution or "",
            "description": invention.description or "",
            "doc_ids": [str(d.document_id) for d in documents],
            "analysis_id": str(latest_analysis.analysis_id) if latest_analysis else "",
            "search_run_id": str(latest_search_run.search_run_id) if latest_search_run else "",
            "comparison_ids": [str(c.comparison_id) for c in comparisons],
            "gap_ids": [str(g.gap_id) for g in gaps],
            "rec_ids": [str(r.recommendation_id) for r in recommendations],
            "include_appendix_urls": options.include_appendix_urls,
            "max_sources": max_sources,
            "confidentiality_label": options.confidentiality_label,
        },
        sort_keys=True,
    )
    input_signature = hashlib.sha256(sig_payload.encode("utf-8")).hexdigest()

    report_title = f"IPR Preliminary Research Report — {invention.title[:160]}"

    def _sec(
        key: str,
        code: str,
        title: str,
        *,
        available: bool,
        summary: str | None = None,
        paragraphs: list[str] | None = None,
        key_values: list[dict[str, str]] | None = None,
        bullets: list[str] | None = None,
        table: dict[str, Any] | None = None,
        empty_reason: str | None = None,
    ) -> dict[str, Any]:
        return {
            "key": key,
            "code": code,
            "title": title,
            "available": available,
            "summary": summary,
            "paragraphs": paragraphs or [],
            "key_values": key_values or [],
            "bullets": bullets or [],
            "table": table,
            "empty_reason": empty_reason,
        }

    # Build rich canonical Sections A-K structured JSON for safe browser preview (zero HTML/disk paths)
    structured_ext = (
        dict(latest_analysis.structured_extraction)
        if latest_analysis and isinstance(latest_analysis.structured_extraction, dict)
        else {}
    )
    doc_bullets = [
        f"{d.file_name} ({d.file_type.upper()}, status={d.extraction_status}"
        + (f", {d.page_count} pages)" if d.page_count else ")")
        for d in documents
    ]
    inv_kv = [
        {"label": "Invention Title", "value": invention.title},
        {"label": "Technical Field", "value": invention.technical_field or "Not specified"},
        {"label": "Submission Status", "value": invention.status},
        {
            "label": "Keywords",
            "value": ", ".join(invention.keywords or []) or "None specified",
        },
    ]
    inv_paragraphs = [
        p
        for label, val in (
            ("Problem Statement", invention.problem_statement),
            ("Proposed Solution", invention.proposed_solution),
            ("Detailed Description", invention.description),
            ("Technical Advantages", invention.advantages),
            ("Existing Technology / Background", invention.existing_technology),
        )
        if val and val.strip()
        for p in (f"{label}: {val.strip()}",)
    ]

    sec_a = _sec(
        "cover",
        "A",
        "Cover & Report Information",
        available=True,
        summary=f"Version {report_version} preliminary research dossier for '{invention.title}'.",
        key_values=[
            {"label": "Report Title", "value": report_title},
            {"label": "Version", "value": f"v{report_version}"},
            {"label": "Confidentiality", "value": options.confidentiality_label},
            {"label": "Generated At (UTC)", "value": generated_at.isoformat()},
            {"label": "Invention Title", "value": invention.title},
            {"label": "Prepared For", "value": owner.name},
            {
                "label": "Organization",
                "value": owner.organization or "Not specified",
            },
        ],
    )

    exec_paragraphs = [
        (
            f"This report compiles saved early-stage research outputs for '{invention.title}' "
            f"({len(documents)} uploaded document(s), {len(features)} extracted feature(s), "
            f"{len(source_entries)} prior-art source(s), {len(comparisons)} comparison(s), "
            f"{len(gaps)} documentation gap(s), and {len(recommendations)} recommendation(s))."
        )
    ]
    if latest_analysis and latest_analysis.ai_summary:
        exec_paragraphs.append(f"Technical Summary: {latest_analysis.ai_summary}")

    sec_b = _sec(
        "executive_summary",
        "B",
        "Executive Summary",
        available=True,
        paragraphs=exec_paragraphs,
        key_values=[
            {"label": "Uploaded Documents", "value": str(len(documents))},
            {"label": "Extracted Features", "value": str(len(features))},
            {"label": "Prior-Art Sources", "value": str(len(source_entries))},
            {"label": "Comparisons", "value": str(len(comparisons))},
            {"label": "Documentation Gaps", "value": str(len(gaps))},
            {"label": "Recommendations", "value": str(len(recommendations))},
        ],
    )

    sec_c = _sec(
        "invention_details",
        "C",
        "Invention Details",
        available=True,
        key_values=inv_kv,
        paragraphs=inv_paragraphs,
        bullets=[*(invention.key_features or []), *doc_bullets],
    )

    if latest_analysis is not None:
        sec_d_paragraphs = []
        if latest_analysis.ai_summary:
            sec_d_paragraphs.append(f"Summary: {latest_analysis.ai_summary}")
        if structured_ext.get("working_mechanism"):
            sec_d_paragraphs.append(
                f"Working Mechanism: {structured_ext['working_mechanism']}"
            )
        sec_d = _sec(
            "ai_feature_analysis",
            "D",
            "AI Feature Analysis",
            available=True,
            paragraphs=sec_d_paragraphs,
            key_values=[
                {
                    "label": "Provider / Method",
                    "value": f"{latest_analysis.llm_provider_used or 'deterministic'} ({latest_analysis.extraction_method or 'deterministic'})",
                },
                {
                    "label": "Completeness Estimate",
                    "value": (
                        f"{latest_analysis.completeness_score}%"
                        if latest_analysis.completeness_score is not None
                        else "Not scored"
                    ),
                },
                {
                    "label": "Deterministic Fallback Used",
                    "value": "Yes" if latest_analysis.is_fallback else "No",
                },
            ],
            table={
                "columns": ["Code", "Feature Name", "Category", "Importance", "Evidence Quote"],
                "rows": [
                    [
                        f.feature_code,
                        f.feature_name,
                        f.feature_type.replace("_", " "),
                        f.importance,
                        (f.evidence_text or "Not cited")[:240],
                    ]
                    for f in features[:25]
                ],
            }
            if features
            else None,
        )
    else:
        sec_d = _sec(
            "ai_feature_analysis",
            "D",
            "AI Feature Analysis",
            available=False,
            empty_reason="AI Feature Analysis was not performed before this report was generated.",
        )

    if latest_search_run is not None:
        sec_e = _sec(
            "prior_art_discovery",
            "E",
            "Prior Art Discovery",
            available=True,
            key_values=[
                {"label": "Discovery Status", "value": latest_search_run.status},
                {"label": "Total Unique Sources", "value": str(len(source_entries))},
                {
                    "label": "Primary Query",
                    "value": str(
                        (latest_search_run.generated_queries or {}).get("primary_query") or "N/A"
                    ),
                },
            ],
            table={
                "columns": ["Provider", "Status", "Results", "Duration / Note"],
                "rows": [
                    [
                        pr.provider_key,
                        pr.status,
                        str(pr.results_count),
                        f"{pr.duration_ms} ms" if pr.duration_ms is not None else (pr.error_detail or "—"),
                    ]
                    for pr in provider_runs
                ],
            }
            if provider_runs
            else None,
            bullets=[
                f"{src.title} ({src.provider}, {src.publication_date or 'No date'})"
                for src in source_entries[:10]
            ],
        )
    else:
        sec_e = _sec(
            "prior_art_discovery",
            "E",
            "Prior Art Discovery",
            available=False,
            empty_reason="Prior Art Discovery was not performed before this report was generated.",
        )

    if comparisons:
        sec_f = _sec(
            "similarity_comparison",
            "F",
            "Similarity Comparison",
            available=True,
            paragraphs=[SIMILARITY_SCORE_DISCLAIMER],
            table={
                "columns": ["Rank", "Source Document", "Model Estimate", "Band", "Method", "Key Finding"],
                "rows": [
                    [
                        f"#{c.rank_order}",
                        c.source_document.title if c.source_document else str(c.source_id),
                        f"{c.model_estimate_percent}%",
                        c.similarity_band,
                        c.comparison_method,
                        (c.findings or "")[:240],
                    ]
                    for c in comparisons
                ],
            },
        )
    else:
        sec_f = _sec(
            "similarity_comparison",
            "F",
            "Similarity Comparison",
            available=False,
            empty_reason="Similarity Comparison was not performed before this report was generated.",
        )

    if gaps:
        sec_g = _sec(
            "technical_gaps",
            "G",
            "Technical Gaps",
            available=True,
            table={
                "columns": ["Severity", "Category", "Gap Title", "Clarification Prompt"],
                "rows": [
                    [
                        g.severity.upper(),
                        g.category.replace("_", " "),
                        g.title,
                        (g.suggested_clarification_question or g.description or "")[:240],
                    ]
                    for g in gaps
                ],
            },
        )
    else:
        sec_g = _sec(
            "technical_gaps",
            "G",
            "Technical Gaps",
            available=False,
            empty_reason="No technical documentation gaps were recorded at report generation time.",
        )

    if recommendations:
        sec_h = _sec(
            "recommendations",
            "H",
            "Recommendations",
            available=True,
            table={
                "columns": ["Priority", "Type", "Title", "Description"],
                "rows": [
                    [
                        r.priority.upper(),
                        r.recommendation_type.replace("_", " "),
                        r.title,
                        (r.description or "")[:280],
                    ]
                    for r in recommendations
                ],
            },
        )
    else:
        sec_h = _sec(
            "recommendations",
            "H",
            "Recommendations",
            available=False,
            empty_reason="No documentation improvement recommendations were recorded at report generation time.",
        )

    sec_i = _sec(
        "methodology",
        "I",
        "Methodology",
        available=True,
        paragraphs=[
            "Document text was extracted strictly from validated PDF, DOCX, and TXT uploads alongside structured invention fields.",
            "Prior-art retrieval queried enabled adapters (OpenAlex, Crossref, arXiv, Demo Patent Corpus, and optionally configured PatentsView) with per-provider failure isolation and DOI/title deduplication.",
            "Similarity scoring used deterministic TF-IDF cosine similarity combined with configurable embeddings / comparison logic where enabled, explicitly labeled as algorithmic/model estimates rather than legal determinations.",
        ],
    )

    if source_entries:
        sec_j = _sec(
            "references",
            "J",
            "References",
            available=True,
            table={
                "columns": ["Title", "Provider", "Type", "DOI / Ref", "Date", "Verified URL"],
                "rows": [
                    [
                        src.title,
                        f"{src.provider}{' (Demo Data)' if src.is_demo_data else ''}",
                        src.source_type.replace("_", " "),
                        src.doi or src.publication_number or "—",
                        src.publication_date or "—",
                        (sanitize_http_url(src.source_url) or "—")
                        if options.include_appendix_urls
                        else "Omitted per report options",
                    ]
                    for src in source_entries
                ],
            },
        )
    else:
        sec_j = _sec(
            "references",
            "J",
            "References",
            available=False,
            empty_reason="No source references were included in this report.",
        )

    sec_k = _sec(
        "legal_disclaimer",
        "K",
        "Legal Disclaimer",
        available=True,
        paragraphs=[REPORT_LEGAL_DISCLAIMER, SIMILARITY_SCORE_DISCLAIMER],
    )

    snapshot = {
        "report_id": str(report_id),
        "report_version": report_version,
        "report_title": report_title,
        "generated_at": generated_at.isoformat(),
        "invention_id": str(invention.invention_id),
        "invention_title": invention.title,
        "sections_available": availability.model_dump(mode="json"),
        "feature_count": len(features),
        "sources_count": len(source_entries),
        "comparisons_count": len(comparisons),
        "gaps_count": len(gaps),
        "recommendations_count": len(recommendations),
        "similarity_disclaimer": SIMILARITY_SCORE_DISCLAIMER,
        "legal_disclaimer": REPORT_LEGAL_DISCLAIMER,
        "sections": [
            sec_a,
            sec_b,
            sec_c,
            sec_d,
            sec_e,
            sec_f,
            sec_g,
            sec_h,
            sec_i,
            sec_j,
            sec_k,
        ],
    }

    return ReportDataBundle(
        report_id=report_id,
        report_version=report_version,
        report_title=report_title,
        confidentiality_label=options.confidentiality_label,
        generated_at=generated_at,
        owner_name=owner.name,
        owner_email=owner.email,
        owner_organization=owner.organization,
        invention=invention,
        documents=documents,
        analysis=latest_analysis,
        extracted_features=features,
        search_run=latest_search_run,
        provider_runs=provider_runs,
        sources=source_entries,
        comparisons=comparisons,
        gaps=gaps,
        recommendations=recommendations,
        availability=availability,
        input_signature=input_signature,
        options=options,
        snapshot_dict=snapshot,
    )
