"""M6 Semantic Similarity, Comparison, Gap Detection & Recommendation persistence service."""

from __future__ import annotations

import hashlib
import json
import logging
import uuid
from typing import Any

import httpx
from fastapi import status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.models.analysis import (
    Analysis,
    Comparison,
    DocumentationGap,
    Recommendation,
    SourceDocument,
)
from app.models.invention import Invention
from app.models.system import InventionSearchRun, InventionSourceMatch, SystemLog
from app.models.user import User
from app.schemas.comparison import (
    CompareInventionRequest,
    CompareRunResponse,
    ComparisonDetailResponse,
    ComparisonItemResponse,
    ComparisonListResponse,
    ComparisonSourceSummary,
    DocumentationGapResponse,
    EvidenceReferenceItem,
    FeatureComparisonItem,
    GAP_LEGAL_DISCLAIMER,
    GapListResponse,
    InventionComparisonContext,
    RecommendationListResponse,
    RecommendationResponse,
    SIMILARITY_SCORE_DISCLAIMER,
)
from app.services.invention_service import _assert_access, get_owned_invention
from app.services.similarity.comparator import compare_invention_against_sources
from app.services.similarity.embeddings import BaseEmbeddingProvider
from app.services.similarity.gap_detector import detect_technical_gaps_and_recommendations

logger = logging.getLogger(__name__)


def _source_to_summary(doc: SourceDocument) -> ComparisonSourceSummary:
    return ComparisonSourceSummary(
        source_id=doc.source_id,
        source_provider=doc.source_provider,
        source_type=doc.source_type,
        doi=doc.doi,
        publication_number=doc.publication_number,
        title=doc.title,
        abstract=doc.abstract,
        authors=list(doc.authors_or_assignees or []),
        publication_date=doc.publication_date,
        original_url=doc.source_url,
        is_demo_data=bool(doc.is_demo_data),
    )


def _comparison_to_response(row: Comparison) -> ComparisonItemResponse:
    feat_items = [
        FeatureComparisonItem.model_validate(item)
        for item in (row.matched_features or [])
    ]
    ev_refs = [
        EvidenceReferenceItem.model_validate(item)
        for item in (row.evidence_references or [])
    ]
    excerpts = (
        [str(x) for x in row.evidence_excerpts]
        if isinstance(row.evidence_excerpts, list)
        else []
    )
    return ComparisonItemResponse(
        comparison_id=row.comparison_id,
        invention_id=row.invention_id,
        analysis_id=row.analysis_id,
        search_run_id=row.search_run_id,
        source_id=row.source_id,
        rank_order=row.rank_order,
        overall_similarity_score=float(row.semantic_score),
        model_estimate_percent=int(row.model_estimate_percent),
        similarity_band=row.similarity_band,  # type: ignore[arg-type]
        score_label=SIMILARITY_SCORE_DISCLAIMER,
        comparison_method=row.comparison_method,
        provider_used=row.provider_used,
        confidence_indicator=row.confidence_indicator,  # type: ignore[arg-type]
        feature_similarity_score=row.feature_similarity_score,
        problem_solution_score=row.problem_solution_score,
        keyword_concept_score=row.keyword_concept_score,
        findings=row.findings,
        feature_comparisons=feat_items,
        differing_features=list(row.differences or []),
        overlapping_concepts=list(row.overlapping_concepts or []),
        further_investigation=list(row.further_investigation or []),
        evidence_excerpts=excerpts,
        evidence_references=ev_refs,
        is_ai_generated=bool(row.is_ai_generated),
        source=_source_to_summary(row.source_document),
        created_at=row.created_at,
    )


def _gap_to_response(row: DocumentationGap) -> DocumentationGapResponse:
    return DocumentationGapResponse(
        gap_id=row.gap_id,
        invention_id=row.invention_id,
        analysis_id=row.analysis_id,
        category=row.category,
        gap_title=row.title,
        description=row.description,
        severity=row.severity,  # type: ignore[arg-type]
        related_feature=row.related_feature,
        evidence_or_reason=row.evidence_or_reason,
        suggested_clarification_question=row.suggested_clarification_question,
        detection_method=row.detection_method,  # type: ignore[arg-type]
        provider_used=row.provider_used,
        created_at=row.created_at,
    )


def _rec_to_response(row: Recommendation) -> RecommendationResponse:
    return RecommendationResponse(
        recommendation_id=row.recommendation_id,
        invention_id=row.invention_id,
        analysis_id=row.analysis_id,
        gap_id=row.gap_id,
        recommendation_type=row.recommendation_type,
        title=row.title,
        description=row.description,
        priority=row.priority,  # type: ignore[arg-type]
        related_feature=row.related_feature,
        grounded_in_sources=list(row.grounded_in_sources or []),
        detection_method=row.detection_method,  # type: ignore[arg-type]
        is_ai_generated=bool(row.is_ai_generated),
        provider_used=row.provider_used,
        created_at=row.created_at,
    )


def _build_compare_signature(
    invention: Invention,
    doc_checksums: list[str],
    analysis_id: uuid.UUID | None,
    source_ids: list[uuid.UUID],
    use_embeddings: bool,
    use_gemini: bool,
    cfg: Settings,
) -> str:
    payload = json.dumps(
        {
            "invention_id": str(invention.invention_id),
            "title": invention.title,
            "technical_field": invention.technical_field or "",
            "problem_statement": invention.problem_statement or "",
            "proposed_solution": invention.proposed_solution or "",
            "description": invention.description or "",
            "key_features": list(invention.key_features or []),
            "advantages": invention.advantages or "",
            "existing_technology": invention.existing_technology or "",
            "keywords": list(invention.keywords or []),
            "doc_checksums": sorted(doc_checksums),
            "analysis_id": str(analysis_id) if analysis_id else "",
            "source_ids": sorted(str(sid) for sid in source_ids),
            "use_embeddings": bool(use_embeddings and cfg.embedding_provider != "none"),
            "embedding_provider": cfg.embedding_provider,
            "use_gemini": bool(use_gemini and cfg.enable_gemini_semantic_comparison),
        },
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _resolve_candidate_sources(
    db: Session,
    invention: Invention,
    requested_source_ids: list[uuid.UUID] | None,
    max_sources: int,
) -> tuple[uuid.UUID | None, list[SourceDocument]]:
    """Resolve prior-art sources associated with this invention from latest M5 run or matches."""
    latest_run = db.execute(
        select(InventionSearchRun)
        .options(
            selectinload(InventionSearchRun.source_matches).selectinload(
                InventionSourceMatch.source_document
            )
        )
        .where(InventionSearchRun.invention_id == invention.invention_id)
        .order_by(InventionSearchRun.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()

    if requested_source_ids:
        matches = db.execute(
            select(InventionSourceMatch)
            .options(selectinload(InventionSourceMatch.source_document))
            .where(
                InventionSourceMatch.invention_id == invention.invention_id,
                InventionSourceMatch.source_id.in_(requested_source_ids),
            )
            .order_by(InventionSourceMatch.rank_order.asc())
        ).scalars().all()
        sources: list[SourceDocument] = []
        seen: set[uuid.UUID] = set()
        for m in matches:
            if m.source_document is not None and m.source_id not in seen:
                seen.add(m.source_id)
                sources.append(m.source_document)
        return (latest_run.search_run_id if latest_run else None), sources[:max_sources]

    if latest_run is None:
        return None, []

    ordered_matches = sorted(
        latest_run.source_matches or [],
        key=lambda m: m.rank_order,
    )
    deduped: list[SourceDocument] = []
    seen_ids: set[uuid.UUID] = set()
    for m in ordered_matches:
        if m.source_document is not None and m.source_id not in seen_ids:
            seen_ids.add(m.source_id)
            deduped.append(m.source_document)
        if len(deduped) >= max_sources:
            break
    return latest_run.search_run_id, deduped


async def run_invention_comparison(
    db: Session,
    invention_id: uuid.UUID,
    current_user: User,
    payload: CompareInventionRequest | None = None,
    settings: Settings | None = None,
    embedding_provider_override: BaseEmbeddingProvider | None = None,
    http_client: httpx.AsyncClient | None = None,
    analysis_override: Analysis | None = None,
) -> CompareRunResponse:
    """Compute (or reuse unchanged) invention comparisons, technical gaps, and recommendations."""
    cfg = settings or get_settings()
    req = payload or CompareInventionRequest()
    invention = get_owned_invention(db, invention_id, current_user)

    completed_docs = [
        d for d in (invention.documents or []) if d.extraction_status == "completed"
    ]
    doc_checksums = [d.sha256_checksum for d in completed_docs]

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

    max_sources = min(req.max_sources, cfg.similarity_top_k_sources)
    search_run_id, candidate_sources = _resolve_candidate_sources(
        db=db,
        invention=invention,
        requested_source_ids=req.source_ids,
        max_sources=max_sources,
    )

    input_signature = _build_compare_signature(
        invention=invention,
        doc_checksums=doc_checksums,
        analysis_id=latest_analysis.analysis_id if latest_analysis else None,
        source_ids=[s.source_id for s in candidate_sources],
        use_embeddings=req.use_embeddings,
        use_gemini=req.use_gemini,
        cfg=cfg,
    )

    # Duplicate comparison guard: reuse persisted comparisons for identical input_signature
    if not req.force_rerun and candidate_sources:
        existing_rows = db.execute(
            select(Comparison)
            .options(selectinload(Comparison.source_document))
            .where(
                Comparison.invention_id == invention.invention_id,
                Comparison.input_signature == input_signature,
            )
            .order_by(Comparison.rank_order.asc())
        ).scalars().all()
        if existing_rows:
            existing_gaps = db.execute(
                select(DocumentationGap)
                .where(DocumentationGap.invention_id == invention.invention_id)
                .order_by(DocumentationGap.created_at.desc())
            ).scalars().all()
            existing_recs = db.execute(
                select(Recommendation)
                .where(Recommendation.invention_id == invention.invention_id)
                .order_by(Recommendation.created_at.desc())
            ).scalars().all()
            first = existing_rows[0]
            return CompareRunResponse(
                invention_id=invention.invention_id,
                analysis_id=first.analysis_id,
                search_run_id=first.search_run_id,
                duplicate_reused=True,
                comparison_method=first.comparison_method,
                provider_used=first.provider_used,
                is_fallback=False,
                warnings=[
                    "Reused existing comparison results matching current invention, features, and sources. Pass force_rerun=true to recompute."
                ],
                score_disclaimer=SIMILARITY_SCORE_DISCLAIMER,
                legal_disclaimer=GAP_LEGAL_DISCLAIMER,
                comparisons=[_comparison_to_response(c) for c in existing_rows if c.source_document is not None],
                gaps=[_gap_to_response(g) for g in existing_gaps],
                recommendations=[_rec_to_response(r) for r in existing_recs],
            )

    comp_output = await compare_invention_against_sources(
        invention=invention,
        sources=candidate_sources,
        analysis=latest_analysis,
        completed_docs=completed_docs,
        settings=cfg,
        use_embeddings=req.use_embeddings,
        use_gemini=req.use_gemini,
        embedding_provider_override=embedding_provider_override,
        http_client=http_client,
    )

    gap_output = await detect_technical_gaps_and_recommendations(
        profile=comp_output.profile,
        completed_docs=completed_docs,
        comparisons=comp_output.comparisons,
        settings=cfg,
        use_gemini=req.use_gemini,
        http_client=http_client,
    )

    all_warnings = list(dict.fromkeys(comp_output.warnings + gap_output.warnings))
    analysis_id = latest_analysis.analysis_id if latest_analysis else None

    persisted_comparisons: list[Comparison] = []
    for draft in comp_output.comparisons:
        comp_row = Comparison(
            invention_id=invention.invention_id,
            analysis_id=analysis_id,
            search_run_id=search_run_id,
            source_id=draft.source.source_id,
            rank_order=draft.rank_order,
            semantic_score=draft.overall_similarity_score,
            model_estimate_percent=draft.model_estimate_percent,
            similarity_band=draft.similarity_band,
            comparison_method=draft.comparison_method,
            provider_used=draft.provider_used,
            confidence_indicator=draft.confidence_indicator,
            feature_similarity_score=draft.feature_similarity_score,
            problem_solution_score=draft.problem_solution_score,
            keyword_concept_score=draft.keyword_concept_score,
            input_signature=input_signature,
            findings=draft.findings,
            matched_features=[fc.model_dump(mode="json") for fc in draft.feature_comparisons],
            differences=draft.differing_features,
            overlapping_concepts=draft.overlapping_concepts,
            further_investigation=draft.further_investigation,
            evidence_excerpts=draft.evidence_excerpts,
            evidence_references=[er.model_dump(mode="json") for er in draft.evidence_references],
            is_ai_generated=draft.is_ai_generated,
        )
        comp_row.source_document = draft.source
        db.add(comp_row)
        persisted_comparisons.append(comp_row)

    # Refresh active technical gaps and recommendations cleanly for this invention
    db.execute(
        delete(Recommendation).where(Recommendation.invention_id == invention.invention_id)
    )
    db.execute(
        delete(DocumentationGap).where(DocumentationGap.invention_id == invention.invention_id)
    )
    db.flush()

    gap_by_title: dict[str, DocumentationGap] = {}
    persisted_gaps: list[DocumentationGap] = []
    for gd in gap_output.gaps:
        gap_row = DocumentationGap(
            invention_id=invention.invention_id,
            analysis_id=analysis_id,
            category=gd.category,
            title=gd.title,
            description=gd.description,
            severity=gd.severity,
            related_feature=gd.related_feature,
            evidence_or_reason=gd.evidence_or_reason,
            suggested_clarification_question=gd.suggested_clarification_question,
            detection_method=gd.detection_method,
            provider_used=gd.provider_used,
        )
        db.add(gap_row)
        persisted_gaps.append(gap_row)
        gap_by_title[gd.title] = gap_row

    db.flush()

    persisted_recs: list[Recommendation] = []
    for rd in gap_output.recommendations:
        linked_gap = gap_by_title.get(rd.gap_title_key) if rd.gap_title_key else None
        rec_row = Recommendation(
            invention_id=invention.invention_id,
            analysis_id=analysis_id,
            gap_id=linked_gap.gap_id if linked_gap else None,
            recommendation_type=rd.recommendation_type,
            title=rd.title,
            description=rd.description,
            priority=rd.priority,
            related_feature=rd.related_feature,
            grounded_in_sources=rd.grounded_in_sources,
            detection_method=rd.detection_method,
            is_ai_generated=rd.is_ai_generated,
            provider_used=rd.provider_used,
        )
        db.add(rec_row)
        persisted_recs.append(rec_row)

    db.add(
        SystemLog(
            user_id=current_user.user_id,
            level="WARNING" if all_warnings else "INFO",
            module="comparison",
            message=(
                f"M6 comparison completed for invention={invention.invention_id}: "
                f"comparisons={len(persisted_comparisons)}, gaps={len(persisted_gaps)}, "
                f"recommendations={len(persisted_recs)}, method={comp_output.comparison_method}."
            ),
        )
    )

    db.commit()
    for row in persisted_comparisons:
        db.refresh(row)
    for g in persisted_gaps:
        db.refresh(g)
    for r in persisted_recs:
        db.refresh(r)

    return CompareRunResponse(
        invention_id=invention.invention_id,
        analysis_id=analysis_id,
        search_run_id=search_run_id,
        duplicate_reused=False,
        comparison_method=comp_output.comparison_method,
        provider_used=comp_output.provider_used,
        is_fallback=comp_output.is_fallback,
        warnings=all_warnings,
        score_disclaimer=SIMILARITY_SCORE_DISCLAIMER,
        legal_disclaimer=GAP_LEGAL_DISCLAIMER,
        comparisons=[_comparison_to_response(c) for c in persisted_comparisons],
        gaps=[_gap_to_response(g) for g in persisted_gaps],
        recommendations=[_rec_to_response(r) for r in persisted_recs],
    )


def list_invention_comparisons(
    db: Session,
    invention_id: uuid.UUID,
    current_user: User,
) -> ComparisonListResponse:
    """List persisted comparisons for an invention with ownership/admin enforcement."""
    invention = get_owned_invention(db, invention_id, current_user)
    rows = db.execute(
        select(Comparison)
        .options(selectinload(Comparison.source_document))
        .where(Comparison.invention_id == invention.invention_id)
        .order_by(Comparison.created_at.desc(), Comparison.rank_order.asc())
    ).scalars().all()

    items = [_comparison_to_response(r) for r in rows if r.source_document is not None]
    return ComparisonListResponse(
        invention_id=invention.invention_id,
        total=len(items),
        latest_comparison_method=items[0].comparison_method if items else None,
        latest_provider_used=items[0].provider_used if items else None,
        score_disclaimer=SIMILARITY_SCORE_DISCLAIMER,
        items=items,
    )


def get_comparison_detail(
    db: Session,
    comparison_id: uuid.UUID,
    current_user: User,
) -> ComparisonDetailResponse:
    """Retrieve one full comparison with side-by-side invention context after RBAC check."""
    row = db.execute(
        select(Comparison)
        .options(
            selectinload(Comparison.source_document),
            selectinload(Comparison.invention),
        )
        .where(Comparison.comparison_id == comparison_id)
    ).scalar_one_or_none()
    if row is None or row.invention is None or row.source_document is None:
        raise AppException(
            code="COMPARISON_NOT_FOUND",
            message="Comparison record not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    _assert_access(row.invention.user_id, current_user)
    base_item = _comparison_to_response(row)
    inv_context = InventionComparisonContext(
        invention_id=row.invention.invention_id,
        title=row.invention.title,
        technical_field=row.invention.technical_field,
        problem_statement=row.invention.problem_statement,
        proposed_solution=row.invention.proposed_solution,
        feature_count=len(base_item.feature_comparisons),
    )
    return ComparisonDetailResponse(
        **base_item.model_dump(),
        invention_context=inv_context,
        legal_disclaimer=SIMILARITY_SCORE_DISCLAIMER,
    )


def list_invention_gaps(
    db: Session,
    invention_id: uuid.UUID,
    current_user: User,
) -> GapListResponse:
    """List technical documentation gaps for an invention with severity counts."""
    invention = get_owned_invention(db, invention_id, current_user)
    rows = db.execute(
        select(DocumentationGap)
        .where(DocumentationGap.invention_id == invention.invention_id)
        .order_by(DocumentationGap.created_at.desc())
    ).scalars().all()

    severity_order = {"high": 0, "medium": 1, "low": 2}
    sorted_rows = sorted(rows, key=lambda g: (severity_order.get(g.severity, 3), g.title))
    items = [_gap_to_response(g) for g in sorted_rows]

    return GapListResponse(
        invention_id=invention.invention_id,
        total=len(items),
        high_count=sum(1 for g in items if g.severity == "high"),
        medium_count=sum(1 for g in items if g.severity == "medium"),
        low_count=sum(1 for g in items if g.severity == "low"),
        legal_disclaimer=GAP_LEGAL_DISCLAIMER,
        items=items,
    )


def list_invention_recommendations(
    db: Session,
    invention_id: uuid.UUID,
    current_user: User,
) -> RecommendationListResponse:
    """List documentation/research recommendations for an invention."""
    invention = get_owned_invention(db, invention_id, current_user)
    rows = db.execute(
        select(Recommendation)
        .where(Recommendation.invention_id == invention.invention_id)
        .order_by(Recommendation.created_at.desc())
    ).scalars().all()

    prio_order = {"high": 0, "medium": 1, "low": 2}
    sorted_rows = sorted(rows, key=lambda r: (prio_order.get(r.priority, 3), r.title))
    items = [_rec_to_response(r) for r in sorted_rows]

    return RecommendationListResponse(
        invention_id=invention.invention_id,
        total=len(items),
        legal_disclaimer=GAP_LEGAL_DISCLAIMER,
        items=items,
    )
