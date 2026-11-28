"""M5 Prior Art Discovery orchestration, PostgreSQL persistence, and RBAC retrieval service."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.models.analysis import Analysis, SourceDocument
from app.models.invention import Invention
from app.models.system import (
    AnalysisSourceRun,
    InventionSearchRun,
    InventionSourceMatch,
    SystemLog,
)
from app.models.user import User
from app.schemas.discovery import (
    DiscoverPriorArtRequest,
    GeneratedQueriesPayload,
    InventionSourcesListResponse,
    MatchedFeatureRef,
    ProviderRunResponse,
    RankedSourceMatchResponse,
    SearchRunListResponse,
    SearchRunResponse,
    SearchRunSummaryResponse,
    SourceDetailResponse,
    SourceDocumentResponse,
)
from app.services.invention_service import _assert_access, get_owned_invention
from app.services.admin_data_sources_service import resolve_provider_runtime_configs
from app.services.search.base import NormalizedSourceCandidate
from app.services.search.manager import execute_discovery_search
from app.services.search.query_generator import generate_search_queries
from app.services.search.ranking import rank_source_candidates

logger = logging.getLogger(__name__)

DISCOVERY_DISCLAIMER = (
    "Preliminary prior-art discovery results and algorithmic relevance estimates are for "
    "early-stage research organization only. They do NOT establish legal novelty, "
    "patentability, infringement, or freedom-to-operate, and do not guarantee coverage "
    "of all patent databases or jurisdictions."
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _to_source_response(doc: SourceDocument) -> SourceDocumentResponse:
    return SourceDocumentResponse(
        source_id=doc.source_id,
        source_provider=doc.source_provider,
        source_type=doc.source_type,
        external_id=doc.external_id,
        doi=doc.doi,
        publication_number=doc.publication_number,
        title=doc.title,
        abstract=doc.abstract,
        authors=list(doc.authors_or_assignees or []),
        publication_date=doc.publication_date,
        original_url=doc.source_url,
        is_demo_data=bool(doc.is_demo_data),
        retrieved_at=doc.retrieved_at,
    )


def _to_match_response(match: InventionSourceMatch) -> RankedSourceMatchResponse:
    raw_feats = match.matched_features or []
    matched_features = [MatchedFeatureRef.model_validate(item) for item in raw_feats]
    return RankedSourceMatchResponse(
        match_id=match.match_id,
        rank_order=match.rank_order,
        relevance_score=float(match.relevance_score),
        relevance_percent=int(match.relevance_percent),
        relevance_band=match.relevance_band,  # type: ignore[arg-type]
        score_explanation=match.score_explanation,
        matched_features=matched_features,
        matched_keywords=list(match.matched_keywords or []),
        source=_to_source_response(match.source_document),
    )


def _to_search_run_response(run: InventionSearchRun) -> SearchRunResponse:
    queries = GeneratedQueriesPayload.model_validate(run.generated_queries or {"primary_query": ""})
    provider_runs = [ProviderRunResponse.model_validate(pr) for pr in (run.provider_runs or [])]
    matches = sorted(
        run.source_matches or [],
        key=lambda m: m.rank_order,
    )
    results = [_to_match_response(m) for m in matches if m.source_document is not None]
    return SearchRunResponse(
        search_run_id=run.search_run_id,
        invention_id=run.invention_id,
        analysis_id=run.analysis_id,
        status=run.status,
        generated_queries=queries,
        total_sources_found=run.total_sources_found,
        warnings=list(run.warnings or []),
        error_message=run.error_message,
        legal_disclaimer=DISCOVERY_DISCLAIMER,
        provider_runs=provider_runs,
        results=results,
        started_at=run.started_at,
        completed_at=run.completed_at,
        created_at=run.created_at,
    )


def _upsert_source_document(
    db: Session,
    cand: NormalizedSourceCandidate,
) -> SourceDocument:
    """Reuse an existing SourceDocument by (provider, external_id) or DOI, or insert new."""
    existing: SourceDocument | None = None
    if cand.external_id:
        existing = db.execute(
            select(SourceDocument).where(
                SourceDocument.source_provider == cand.source_provider,
                SourceDocument.external_id == cand.external_id,
            )
        ).scalar_one_or_none()
    if existing is None and cand.doi:
        existing = db.execute(
            select(SourceDocument).where(SourceDocument.doi == cand.doi).limit(1)
        ).scalar_one_or_none()

    if existing is not None:
        if not existing.abstract and cand.abstract:
            existing.abstract = cand.abstract
        if not existing.authors_or_assignees and cand.authors:
            existing.authors_or_assignees = cand.authors
        if not existing.publication_date and cand.publication_date:
            existing.publication_date = cand.publication_date
        if not existing.source_url and cand.original_url:
            existing.source_url = cand.original_url
        db.add(existing)
        return existing

    doc = SourceDocument(
        source_provider=cand.source_provider,
        source_type=cand.source_type,
        external_id=cand.external_id,
        doi=cand.doi,
        publication_number=cand.publication_number,
        title=cand.title,
        abstract=cand.abstract,
        authors_or_assignees=cand.authors,
        publication_date=cand.publication_date,
        source_url=cand.original_url,
        is_demo_data=cand.is_demo_data,
        raw_metadata=cand.raw_metadata,
        retrieved_at=cand.retrieved_at,
    )
    db.add(doc)
    db.flush()
    return doc


async def discover_prior_art(
    db: Session,
    invention_id: uuid.UUID,
    current_user: User,
    payload: DiscoverPriorArtRequest | None = None,
    settings: Settings | None = None,
    analysis_override: Analysis | None = None,
) -> SearchRunResponse:
    """Generate queries, run configured search providers, rank results, and persist to PostgreSQL."""
    cfg = settings or get_settings()
    invention = get_owned_invention(db, invention_id, current_user)

    # Load provided pipeline analysis or latest completed M4 analysis & extracted features if available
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

    extracted_features = (
        list(latest_analysis.extracted_features) if latest_analysis else []
    )
    analysis_keywords = (
        list(latest_analysis.search_keywords)
        if latest_analysis and isinstance(latest_analysis.search_keywords, list)
        else None
    )

    queries = generate_search_queries(
        invention=invention,
        extracted_features=extracted_features,
        analysis_keywords=analysis_keywords,
    )

    now = _utcnow()
    search_run = InventionSearchRun(
        invention_id=invention.invention_id,
        analysis_id=latest_analysis.analysis_id if latest_analysis else None,
        status="running",
        generated_queries=queries.model_dump(mode="json"),
        started_at=now,
    )
    db.add(search_run)
    db.flush()

    selected = payload.providers if payload else None
    max_per_provider = payload.max_results_per_provider if payload else None
    per_provider_settings, config_ids = resolve_provider_runtime_configs(db, cfg)

    outcomes, deduped_candidates = await execute_discovery_search(
        queries=queries,
        selected_providers=selected,
        max_results_per_provider=max_per_provider,
        settings=cfg,
        provider_settings_override=per_provider_settings or None,
    )

    warnings: list[str] = []
    failed_providers = 0
    attempted_providers = 0
    provider_run_rows: list[AnalysisSourceRun] = []
    for outcome in outcomes:
        if outcome.status != "skipped":
            attempted_providers += 1
        if outcome.status in {"failed", "timeout", "rate_limited"}:
            failed_providers += 1
            warnings.append(
                f"{outcome.provider_key}: {outcome.error_detail or outcome.status}"
            )
        run_row = AnalysisSourceRun(
            analysis_id=latest_analysis.analysis_id if latest_analysis else None,
            search_run_id=search_run.search_run_id,
            source_config_id=config_ids.get(outcome.provider_key),
            provider_key=outcome.provider_key,
            query_used=outcome.query_used,
            status=outcome.status,
            results_count=len(outcome.results),
            error_detail=outcome.error_detail,
            duration_ms=outcome.duration_ms,
        )
        db.add(run_row)
        provider_run_rows.append(run_row)

    ranked = rank_source_candidates(
        invention=invention,
        candidates=deduped_candidates,
        queries=queries,
        extracted_features=extracted_features,
        analysis_keywords=analysis_keywords,
    )

    match_rows: list[InventionSourceMatch] = []
    for item in ranked:
        source_doc = _upsert_source_document(db, item.candidate)
        match_row = InventionSourceMatch(
            search_run_id=search_run.search_run_id,
            invention_id=invention.invention_id,
            source_id=source_doc.source_id,
            rank_order=item.rank_order,
            relevance_score=item.relevance_score,
            relevance_percent=item.relevance_percent,
            relevance_band=item.relevance_band,
            score_explanation=item.score_explanation,
            matched_features=[mf.model_dump(mode="json") for mf in item.matched_features],
            matched_keywords=item.matched_keywords,
        )
        match_row.source_document = source_doc
        db.add(match_row)
        match_rows.append(match_row)

    if attempted_providers > 0 and failed_providers == attempted_providers and not match_rows:
        search_run.status = "failed"
        search_run.error_message = "All enabled prior-art search providers failed or timed out."
    elif warnings:
        search_run.status = "completed_with_warnings"
    else:
        search_run.status = "completed"

    search_run.total_sources_found = len(match_rows)
    search_run.warnings = warnings
    search_run.completed_at = _utcnow()
    search_run.provider_runs = provider_run_rows
    search_run.source_matches = match_rows

    db.add(
        SystemLog(
            user_id=current_user.user_id,
            level="WARNING" if warnings else "INFO",
            module="discovery",
            message=(
                f"Prior-art discovery finished with status='{search_run.status}', "
                f"sources={len(match_rows)}, providers_attempted={attempted_providers}."
            ),
        )
    )
    db.commit()
    db.refresh(search_run)
    return _to_search_run_response(search_run)


def list_invention_search_runs(
    db: Session,
    invention_id: uuid.UUID,
    current_user: User,
) -> SearchRunListResponse:
    """List all discovery runs for an owned invention."""
    invention = get_owned_invention(db, invention_id, current_user)
    rows = db.execute(
        select(InventionSearchRun)
        .options(selectinload(InventionSearchRun.provider_runs))
        .where(InventionSearchRun.invention_id == invention.invention_id)
        .order_by(InventionSearchRun.created_at.desc())
    ).scalars().all()

    items = [
        SearchRunSummaryResponse(
            search_run_id=r.search_run_id,
            invention_id=r.invention_id,
            analysis_id=r.analysis_id,
            status=r.status,
            total_sources_found=r.total_sources_found,
            warnings=list(r.warnings or []),
            provider_runs=[
                ProviderRunResponse.model_validate(pr) for pr in (r.provider_runs or [])
            ],
            started_at=r.started_at,
            completed_at=r.completed_at,
            created_at=r.created_at,
        )
        for r in rows
    ]
    return SearchRunListResponse(
        invention_id=invention.invention_id,
        items=items,
        total=len(items),
    )


def get_search_run_detail(
    db: Session,
    run_id: uuid.UUID,
    current_user: User,
) -> SearchRunResponse:
    """Retrieve a single search run with provider statuses and ranked sources (owner/admin)."""
    run = db.execute(
        select(InventionSearchRun)
        .options(
            selectinload(InventionSearchRun.invention),
            selectinload(InventionSearchRun.provider_runs),
            selectinload(InventionSearchRun.source_matches).selectinload(
                InventionSourceMatch.source_document
            ),
        )
        .where(InventionSearchRun.search_run_id == run_id)
    ).scalar_one_or_none()

    if run is None or run.invention is None:
        raise AppException(
            code="SEARCH_RUN_NOT_FOUND",
            message="Prior-art search run not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    _assert_access(run.invention.user_id, current_user)
    return _to_search_run_response(run)


def list_invention_sources(
    db: Session,
    invention_id: uuid.UUID,
    current_user: User,
    search_run_id: uuid.UUID | None = None,
) -> InventionSourcesListResponse:
    """Return ranked matched prior-art sources for an invention (latest run by default)."""
    invention = get_owned_invention(db, invention_id, current_user)

    run_stmt = (
        select(InventionSearchRun)
        .options(
            selectinload(InventionSearchRun.source_matches).selectinload(
                InventionSourceMatch.source_document
            )
        )
        .where(InventionSearchRun.invention_id == invention.invention_id)
    )
    if search_run_id is not None:
        run_stmt = run_stmt.where(InventionSearchRun.search_run_id == search_run_id)
    else:
        run_stmt = run_stmt.order_by(InventionSearchRun.created_at.desc()).limit(1)

    target_run = db.execute(run_stmt).scalar_one_or_none()
    if target_run is None:
        return InventionSourcesListResponse(
            invention_id=invention.invention_id,
            search_run_id=None,
            legal_disclaimer=DISCOVERY_DISCLAIMER,
            items=[],
            total=0,
        )

    matches = sorted(target_run.source_matches or [], key=lambda m: m.rank_order)
    items = [_to_match_response(m) for m in matches if m.source_document is not None]
    return InventionSourcesListResponse(
        invention_id=invention.invention_id,
        search_run_id=target_run.search_run_id,
        legal_disclaimer=DISCOVERY_DISCLAIMER,
        items=items,
        total=len(items),
    )


def get_source_detail(
    db: Session,
    source_id: uuid.UUID,
    current_user: User,
) -> SourceDetailResponse:
    """Return source document metadata if the user owns a matched invention (or is admin)."""
    doc = db.execute(
        select(SourceDocument).where(SourceDocument.source_id == source_id)
    ).scalar_one_or_none()
    if doc is None:
        raise AppException(
            code="SOURCE_NOT_FOUND",
            message="Source document not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    match_rows = db.execute(
        select(InventionSourceMatch)
        .options(selectinload(InventionSourceMatch.search_run).selectinload(InventionSearchRun.invention))
        .where(InventionSourceMatch.source_id == source_id)
    ).scalars().all()

    if current_user.role != "admin":
        owns_match = any(
            m.search_run is not None
            and m.search_run.invention is not None
            and m.search_run.invention.user_id == current_user.user_id
            for m in match_rows
        )
        if not owns_match:
            raise AppException(
                code="FORBIDDEN",
                message="You do not have permission to access this source record.",
                status_code=status.HTTP_403_FORBIDDEN,
            )

    visible_matches = [
        {
            "invention_id": str(m.invention_id),
            "search_run_id": str(m.search_run_id),
            "relevance_percent": m.relevance_percent,
            "relevance_band": m.relevance_band,
            "score_explanation": m.score_explanation,
            "matched_features": m.matched_features or [],
            "matched_keywords": m.matched_keywords or [],
        }
        for m in match_rows
        if current_user.role == "admin"
        or (
            m.search_run is not None
            and m.search_run.invention is not None
            and m.search_run.invention.user_id == current_user.user_id
        )
    ]

    return SourceDetailResponse(
        source=_to_source_response(doc),
        legal_disclaimer=DISCOVERY_DISCLAIMER,
        matches=visible_matches,
    )
