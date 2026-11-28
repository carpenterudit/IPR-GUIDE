"""M4 Analysis Pipeline: input preparation, duplicate guard, AI extraction, and PostgreSQL persistence."""

from __future__ import annotations

import hashlib
import json
import logging
import uuid
from datetime import datetime, timezone

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.models.analysis import Analysis, ExtractedFeature
from app.models.invention import Document, Invention
from app.models.system import SystemLog
from app.models.user import User
from app.schemas.analysis import (
    AnalysisListResponse,
    AnalysisResponse,
    AnalysisSummaryResponse,
    ExtractedFeatureListResponse,
    ExtractedFeatureResponse,
    StructuredExtractionPayload,
)
from app.services.ai.base import (
    PRELIMINARY_RESEARCH_DISCLAIMER,
    AIProviderError,
    InventionInputBundle,
)
from app.services.ai.factory import run_extraction_with_provider
from app.services.invention_service import _assert_access, get_owned_invention

logger = logging.getLogger(__name__)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _build_input_bundle(
    invention: Invention,
    completed_docs: list[Document],
    max_chars: int,
) -> tuple[InventionInputBundle, str]:
    """Assemble sanitized input text and deterministic SHA-256 input_hash."""
    text_parts: list[str] = []
    for label, val in (
        ("Title", invention.title),
        ("Technical Field", invention.technical_field),
        ("Problem Statement", invention.problem_statement),
        ("Proposed Solution", invention.proposed_solution),
        ("Detailed Description", invention.description),
        ("Advantages", invention.advantages),
        ("Existing Technology", invention.existing_technology),
    ):
        if val and val.strip():
            text_parts.append(f"{label}: {val.strip()}")

    key_features = [str(f).strip() for f in (invention.key_features or []) if str(f).strip()]
    if key_features:
        text_parts.append("Key Features:\n- " + "\n- ".join(key_features))

    keywords = [str(k).strip() for k in (invention.keywords or []) if str(k).strip()]
    if keywords:
        text_parts.append("Keywords: " + ", ".join(keywords))

    doc_sections: list[tuple[str, str]] = []
    doc_checksums: list[str] = []
    for doc in sorted(completed_docs, key=lambda d: str(d.document_id)):
        if doc.extracted_text and doc.extracted_text.strip():
            doc_sections.append((doc.file_name, doc.extracted_text.strip()))
            doc_checksums.append(doc.sha256_checksum)
            text_parts.append(f"[Document: {doc.file_name}]\n{doc.extracted_text.strip()}")

    combined = "\n\n".join(text_parts).strip()

    # Require substantive technical content beyond title alone
    substantive_len = sum(
        len(x.strip())
        for x in (
            invention.problem_statement or "",
            invention.proposed_solution or "",
            invention.description or "",
            invention.advantages or "",
            invention.existing_technology or "",
            " ".join(key_features),
            " ".join(t for _, t in doc_sections),
        )
        if x
    )
    if substantive_len < 20:
        raise AppException(
            code="INSUFFICIENT_INVENTION_INPUT",
            message=(
                "Please add at least 20 characters of technical description (problem, solution, "
                "description, key features) or upload a completed PDF/DOCX/TXT document before analyzing."
            ),
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )

    if len(combined) > max_chars:
        combined = combined[:max_chars]

    hash_payload = json.dumps(
        {
            "title": invention.title.strip(),
            "technical_field": (invention.technical_field or "").strip(),
            "problem_statement": (invention.problem_statement or "").strip(),
            "proposed_solution": (invention.proposed_solution or "").strip(),
            "description": (invention.description or "").strip(),
            "key_features": key_features,
            "advantages": (invention.advantages or "").strip(),
            "existing_technology": (invention.existing_technology or "").strip(),
            "keywords": keywords,
            "doc_checksums": doc_checksums,
        },
        sort_keys=True,
    )
    input_hash = hashlib.sha256(hash_payload.encode("utf-8")).hexdigest()

    bundle = InventionInputBundle(
        title=invention.title.strip(),
        technical_field=invention.technical_field,
        problem_statement=invention.problem_statement,
        proposed_solution=invention.proposed_solution,
        description=invention.description,
        key_features=key_features,
        advantages=invention.advantages,
        existing_technology=invention.existing_technology,
        keywords=keywords,
        document_sections=doc_sections,
        combined_source_text=combined,
    )
    return bundle, input_hash


def _to_feature_response(row: ExtractedFeature) -> ExtractedFeatureResponse:
    return ExtractedFeatureResponse(
        feature_id=row.feature_id,
        analysis_id=row.analysis_id,
        feature_code=row.feature_code,
        feature_name=row.feature_name,
        description=row.feature_text,
        feature_category=row.feature_type,
        evidence_text=row.evidence_text,
        source_reference=row.source_reference,
        confidence_score=row.confidence_score,
        extraction_method=row.extraction_method,  # type: ignore[arg-type]
        importance=row.importance,
        created_at=row.created_at,
    )


def _to_analysis_response(
    analysis: Analysis, duplicate_reused: bool = False
) -> AnalysisResponse:
    structured = (
        StructuredExtractionPayload.model_validate(analysis.structured_extraction)
        if analysis.structured_extraction
        else None
    )
    keywords = (
        list(analysis.search_keywords)
        if isinstance(analysis.search_keywords, list)
        else None
    )
    features = sorted(
        analysis.extracted_features or [],
        key=lambda f: (
            int(f.feature_code[1:]) if f.feature_code.startswith("F") and f.feature_code[1:].isdigit() else 999,
            str(f.feature_id),
        ),
    )
    return AnalysisResponse(
        analysis_id=analysis.analysis_id,
        invention_id=analysis.invention_id,
        status=analysis.status,
        current_stage=analysis.current_stage,
        progress_percent=analysis.progress_percent,
        extraction_method=analysis.extraction_method,
        is_fallback=bool(analysis.is_fallback),
        llm_provider_used=analysis.llm_provider_used,
        ai_summary=analysis.ai_summary,
        structured_extraction=structured,
        search_keywords=keywords,
        completeness_score=analysis.completeness_score,
        warnings=list(analysis.warnings or []),
        error_message=analysis.error_message,
        duplicate_reused=duplicate_reused,
        legal_disclaimer=PRELIMINARY_RESEARCH_DISCLAIMER,
        extracted_features=[_to_feature_response(f) for f in features],
        started_at=analysis.started_at,
        completed_at=analysis.completed_at,
        created_at=analysis.created_at,
    )


async def run_feature_extraction_analysis(
    db: Session,
    invention_id: uuid.UUID,
    current_user: User,
    force_rerun: bool = False,
    settings: Settings | None = None,
    target_analysis: Analysis | None = None,
) -> AnalysisResponse:
    """Execute or reuse M4 AI/deterministic feature extraction for an invention."""
    cfg = settings or get_settings()
    invention = get_owned_invention(db, invention_id, current_user)
    completed_docs = [
        d for d in (invention.documents or []) if d.extraction_status == "completed"
    ]

    bundle, input_hash = _build_input_bundle(
        invention=invention,
        completed_docs=completed_docs,
        max_chars=cfg.ai_max_input_chars,
    )

    if not force_rerun and target_analysis is None:
        existing_stmt = (
            select(Analysis)
            .options(selectinload(Analysis.extracted_features))
            .where(
                Analysis.invention_id == invention.invention_id,
                Analysis.input_hash == input_hash,
                Analysis.status.in_(["pending", "processing", "completed"]),
            )
            .order_by(Analysis.created_at.desc())
            .limit(1)
        )
        existing = db.execute(existing_stmt).scalar_one_or_none()
        if existing is not None:
            return _to_analysis_response(existing, duplicate_reused=True)

    now = _utcnow()
    if target_analysis is not None:
        analysis = target_analysis
        analysis.input_hash = input_hash
        if analysis.started_at is None:
            analysis.started_at = now
        analysis.updated_at = now
        analysis.extracted_features = []
        db.flush()
    else:
        analysis = Analysis(
            invention_id=invention.invention_id,
            status="pending",
            current_stage="pending",
            progress_percent=0,
            input_hash=input_hash,
            started_at=now,
            updated_at=now,
        )
        db.add(analysis)
        db.flush()

        analysis.status = "processing"
        analysis.current_stage = "extracting_features"
        analysis.progress_percent = 30
        analysis.updated_at = now
        db.flush()

    try:
        result = await run_extraction_with_provider(bundle, settings=cfg)
    except AIProviderError as exc:
        analysis.status = "failed"
        analysis.current_stage = "failed"
        analysis.progress_percent = 0
        analysis.error_message = str(exc)
        analysis.completed_at = _utcnow()
        db.add(
            SystemLog(
                user_id=current_user.user_id,
                level="ERROR",
                module="ai_extraction",
                message=f"Feature extraction failed: {exc}",
            )
        )
        db.commit()
        raise AppException(
            code="AI_EXTRACTION_FAILED",
            message=f"Feature extraction failed: {exc}",
            status_code=status.HTTP_502_BAD_GATEWAY,
        ) from exc

    payload = result.payload
    combined_features = list(payload.core_technical_features) + list(
        payload.supporting_features
    )

    # Deduplicate across all persisted feature rows
    persisted_features: list[ExtractedFeature] = []
    seen_keys: set[tuple[str, str]] = set()
    code_idx = 1
    for feat in combined_features:
        dedupe_key = (feat.feature_name.lower(), feat.description.lower())
        if dedupe_key in seen_keys:
            continue
        seen_keys.add(dedupe_key)
        row = ExtractedFeature(
            analysis_id=analysis.analysis_id,
            feature_code=f"F{code_idx}",
            feature_name=feat.feature_name,
            feature_text=feat.description,
            feature_type=feat.feature_category,
            evidence_text=feat.evidence_text,
            source_reference=feat.source_reference,
            confidence_score=feat.confidence_score,
            extraction_method=result.extraction_method,
            importance=feat.importance,
        )
        db.add(row)
        persisted_features.append(row)
        code_idx += 1

    # Estimate documentation readiness score based on missing info
    missing_count = len(payload.missing_or_unclear_info)
    completeness = max(20, min(100, 100 - missing_count * 12))

    fin_now = _utcnow()
    if target_analysis is None:
        analysis.status = "completed"
        analysis.current_stage = "completed"
        analysis.progress_percent = 100
        analysis.completed_at = fin_now
    analysis.extraction_method = result.extraction_method
    analysis.is_fallback = result.is_fallback
    analysis.llm_provider_used = result.provider_name
    analysis.ai_summary = payload.summary
    analysis.structured_extraction = payload.model_dump(mode="json")
    analysis.search_keywords = payload.technical_keywords
    analysis.completeness_score = completeness
    existing_warnings = list(analysis.warnings or []) if target_analysis is not None else []
    analysis.warnings = list(dict.fromkeys(existing_warnings + list(result.warnings)))
    analysis.updated_at = fin_now
    analysis.extracted_features = persisted_features

    db.add(
        SystemLog(
            user_id=current_user.user_id,
            level="WARNING" if result.is_fallback else "INFO",
            module="ai_extraction",
            message=(
                f"Feature extraction completed using {result.provider_name} "
                f"(method={result.extraction_method}, features={len(persisted_features)})."
            ),
        )
    )
    db.commit()
    db.refresh(analysis)
    return _to_analysis_response(analysis, duplicate_reused=False)


def list_invention_analyses(
    db: Session,
    invention_id: uuid.UUID,
    current_user: User,
) -> AnalysisListResponse:
    """List analyses for an invention (owner or admin only)."""
    invention = get_owned_invention(db, invention_id, current_user)
    stmt = (
        select(Analysis)
        .options(selectinload(Analysis.extracted_features))
        .where(Analysis.invention_id == invention.invention_id)
        .order_by(Analysis.created_at.desc())
    )
    rows = db.execute(stmt).scalars().all()
    items = [
        AnalysisSummaryResponse(
            analysis_id=a.analysis_id,
            invention_id=a.invention_id,
            status=a.status,
            current_stage=a.current_stage,
            progress_percent=a.progress_percent,
            extraction_method=a.extraction_method,
            is_fallback=bool(a.is_fallback),
            llm_provider_used=a.llm_provider_used,
            completeness_score=a.completeness_score,
            feature_count=len(a.extracted_features or []),
            warnings=list(a.warnings or []),
            error_message=a.error_message,
            started_at=a.started_at,
            completed_at=a.completed_at,
            created_at=a.created_at,
        )
        for a in rows
    ]
    return AnalysisListResponse(
        invention_id=invention.invention_id,
        items=items,
        total=len(items),
    )


def get_owned_analysis(
    db: Session,
    analysis_id: uuid.UUID,
    current_user: User,
) -> Analysis:
    """Fetch an analysis with features and enforce parent invention owner/admin RBAC."""
    stmt = (
        select(Analysis)
        .options(
            selectinload(Analysis.invention),
            selectinload(Analysis.extracted_features),
        )
        .where(Analysis.analysis_id == analysis_id)
    )
    analysis = db.execute(stmt).scalar_one_or_none()
    if analysis is None or analysis.invention is None:
        raise AppException(
            code="ANALYSIS_NOT_FOUND",
            message="Analysis not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    _assert_access(analysis.invention.user_id, current_user)
    return analysis


def get_analysis_detail(
    db: Session,
    analysis_id: uuid.UUID,
    current_user: User,
) -> AnalysisResponse:
    analysis = get_owned_analysis(db, analysis_id, current_user)
    return _to_analysis_response(analysis, duplicate_reused=False)


def get_analysis_features(
    db: Session,
    analysis_id: uuid.UUID,
    current_user: User,
) -> ExtractedFeatureListResponse:
    analysis = get_owned_analysis(db, analysis_id, current_user)
    sorted_features = sorted(
        analysis.extracted_features or [],
        key=lambda f: (
            int(f.feature_code[1:]) if f.feature_code.startswith("F") and f.feature_code[1:].isdigit() else 999,
            str(f.feature_id),
        ),
    )
    items = [_to_feature_response(f) for f in sorted_features]
    return ExtractedFeatureListResponse(
        analysis_id=analysis.analysis_id,
        items=items,
        total=len(items),
    )
