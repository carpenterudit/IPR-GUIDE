"""M9.1 Unified Asynchronous Analysis Pipeline Orchestrator.

Coordinates M3 document readiness, M4 feature extraction, M5 prior-art discovery,
M6 similarity/gap analysis, and optional M7 PDF report generation using existing
domain services while persisting stage progress to PostgreSQL.

Concurrency & Durability Note:
FastAPI BackgroundTasks runs in-process asynchronously; it is NOT a distributed
queue broker. To protect against process restarts or crashed tasks, stale
'queued'/'processing' pipeline jobs exceeding ``pipeline_stale_timeout_seconds``
are automatically transitioned to 'failed' so users can safely retry or start
new executions.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.models.analysis import Analysis, Comparison, Report
from app.models.invention import Invention
from app.models.system import InventionSearchRun, SystemLog
from app.models.user import User
from app.schemas.analysis import (
    PipelineHistoryItem,
    PipelineHistoryListResponse,
    PipelineRetryResponse,
    PipelineStartRequest,
    PipelineStartResponse,
    PipelineStatusResponse,
)
from app.schemas.comparison import CompareInventionRequest
from app.schemas.discovery import DiscoverPriorArtRequest
from app.schemas.report import GenerateReportRequest
from app.services import (
    analysis_service,
    comparison_service,
    discovery_service,
    report_service,
)
from app.services.ai.base import PRELIMINARY_RESEARCH_DISCLAIMER
from app.services.invention_service import _assert_access, get_owned_invention

logger = logging.getLogger(__name__)

PIPELINE_STAGES_ORDER: tuple[str, ...] = (
    "validating_documents",
    "extracting_features",
    "discovering_prior_art",
    "comparing_results",
    "generating_report",
)

STAGE_PROGRESS: dict[str, int] = {
    "queued": 0,
    "pending": 0,
    "validating_documents": 10,
    "extracting_features": 30,
    "discovering_prior_art": 50,
    "comparing_results": 75,
    "generating_report": 90,
    "completed": 100,
}

ACTIVE_PIPELINE_STATUSES = ("queued", "processing")

# In-process concurrency protection per invention_id and active task tracking.
_active_in_process_runs: set[uuid.UUID] = set()
_invention_locks: dict[uuid.UUID, asyncio.Lock] = {}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _get_invention_lock(invention_id: uuid.UUID) -> asyncio.Lock:
    lock = _invention_locks.get(invention_id)
    if lock is None:
        lock = asyncio.Lock()
        _invention_locks[invention_id] = lock
    return lock


def _sanitize_error_message(stage: str, exc: Exception) -> str:
    """Return user-safe, redacted failure text without internal paths or secrets."""
    if isinstance(exc, AppException):
        return f"Stage '{stage}' failed: {exc.message}"
    return f"Stage '{stage}' failed unexpectedly ({type(exc).__name__}). Please retry."


def _to_status_response(analysis: Analysis) -> PipelineStatusResponse:
    now_fallback = analysis.updated_at or analysis.completed_at or analysis.created_at
    return PipelineStatusResponse(
        analysis_id=analysis.analysis_id,
        invention_id=analysis.invention_id,
        execution_mode=analysis.execution_mode,
        status=analysis.status,
        current_stage=analysis.current_stage,
        progress_percent=int(analysis.progress_percent or 0),
        generate_report=bool(analysis.generate_report),
        completed_stages=list(analysis.completed_stages or []),
        stage_results=dict(analysis.stage_results or {}),
        warnings=list(analysis.warnings or []),
        error_message=analysis.error_message,
        legal_disclaimer=PRELIMINARY_RESEARCH_DISCLAIMER,
        started_at=analysis.started_at,
        completed_at=analysis.completed_at,
        created_at=analysis.created_at,
        updated_at=now_fallback,
    )


def recover_stale_pipelines(
    db: Session,
    *,
    invention_id: uuid.UUID | None = None,
    settings: Settings | None = None,
    force_all_active: bool = False,
) -> int:
    """Transition orphaned queued/processing pipeline jobs to failed so they can recover."""
    cfg = settings or get_settings()
    now = _utcnow()
    cutoff = now - timedelta(seconds=cfg.pipeline_stale_timeout_seconds)

    stmt = select(Analysis).where(
        Analysis.execution_mode == "pipeline",
        Analysis.status.in_(ACTIVE_PIPELINE_STATUSES),
    )
    if invention_id is not None:
        stmt = stmt.where(Analysis.invention_id == invention_id)

    active_rows = db.execute(stmt).scalars().all()
    recovered = 0
    for row in active_rows:
        if not force_all_active and row.analysis_id in _active_in_process_runs:
            continue
        last_touch = row.updated_at or row.started_at or row.created_at
        if not force_all_active and last_touch is not None and _as_utc(last_touch) >= cutoff:
            continue

        stale_stage = row.current_stage
        row.status = "failed"
        row.error_message = (
            f"Pipeline execution in stage '{stale_stage}' timed out or was interrupted "
            "before completion (stale job recovered). You may safely retry this analysis."
        )
        row.completed_at = now
        row.updated_at = now
        warnings = list(row.warnings or [])
        stale_note = f"Stale execution in '{stale_stage}' was marked failed for safe recovery."
        if stale_note not in warnings:
            warnings.append(stale_note)
        row.warnings = warnings

        stage_results = dict(row.stage_results or {})
        stage_results["stale_recovered_at"] = now.isoformat()
        stage_results["failed_stage"] = stale_stage
        row.stage_results = stage_results

        db.add(
            SystemLog(
                level="WARNING",
                module="pipeline_orchestrator",
                message=(
                    f"Recovered stale pipeline analysis_id={row.analysis_id} "
                    f"from stage='{stale_stage}'."
                ),
            )
        )
        recovered += 1

    if recovered > 0:
        db.commit()
    return recovered


class AnalysisOrchestrator:
    """Coordinates M9.1 unified pipeline lifecycle, recovery, and persistence."""

    @staticmethod
    def start_pipeline(
        db: Session,
        current_user: User,
        payload: PipelineStartRequest,
        settings: Settings | None = None,
    ) -> PipelineStartResponse:
        """Validate ownership, guard duplicates, and persist a queued pipeline record."""
        cfg = settings or get_settings()
        invention = get_owned_invention(db, payload.invention_id, current_user)

        recover_stale_pipelines(db, invention_id=invention.invention_id, settings=cfg)

        active = db.execute(
            select(Analysis)
            .where(
                Analysis.invention_id == invention.invention_id,
                Analysis.execution_mode == "pipeline",
                Analysis.status.in_(ACTIVE_PIPELINE_STATUSES),
            )
            .order_by(Analysis.created_at.desc())
            .limit(1)
        ).scalar_one_or_none()

        if active is not None:
            raise AppException(
                code="PIPELINE_ALREADY_ACTIVE",
                message="An analysis pipeline is already queued or running for this invention.",
                status_code=status.HTTP_409_CONFLICT,
                details={
                    "active_analysis_id": str(active.analysis_id),
                    "current_stage": active.current_stage,
                    "status": active.status,
                },
            )

        now = _utcnow()
        analysis = Analysis(
            invention_id=invention.invention_id,
            execution_mode="pipeline",
            status="queued",
            current_stage="queued",
            progress_percent=0,
            generate_report=bool(payload.generate_report),
            completed_stages=[],
            stage_results={
                "options": {
                    "force_rerun": bool(payload.force_rerun),
                    "include_appendix_urls": bool(payload.include_appendix_urls),
                },
                "retry_count": 0,
                "execution_history": [],
            },
            warnings=[],
            started_at=now,
            created_at=now,
            updated_at=now,
        )
        db.add(analysis)
        db.add(
            SystemLog(
                user_id=current_user.user_id,
                level="INFO",
                module="pipeline_orchestrator",
                message=(
                    f"Queued unified analysis pipeline analysis_id={analysis.analysis_id} "
                    f"for invention_id={invention.invention_id} (generate_report={payload.generate_report})."
                ),
            )
        )
        db.commit()
        db.refresh(analysis)

        return PipelineStartResponse(
            analysis_id=analysis.analysis_id,
            invention_id=analysis.invention_id,
            execution_mode=analysis.execution_mode,
            status=analysis.status,
            current_stage=analysis.current_stage,
            progress_percent=analysis.progress_percent,
            generate_report=analysis.generate_report,
            completed_stages=list(analysis.completed_stages or []),
            execution_note=(
                "Queued via in-process FastAPI BackgroundTasks with PostgreSQL stage persistence "
                "and stale-job recovery (not a distributed broker queue)."
            ),
            legal_disclaimer=PRELIMINARY_RESEARCH_DISCLAIMER,
            started_at=analysis.started_at,
            created_at=analysis.created_at,
            updated_at=analysis.updated_at or analysis.created_at,
        )

    @staticmethod
    async def execute_pipeline(
        db: Session,
        analysis_id: uuid.UUID,
        actor_user_id: uuid.UUID,
        settings: Settings | None = None,
        on_stage_transition: Callable[[str, int], None] | None = None,
    ) -> PipelineStatusResponse | None:
        """Execute pending/incomplete pipeline stages in strict monotonic order."""
        cfg = settings or get_settings()
        analysis = db.execute(
            select(Analysis)
            .options(selectinload(Analysis.extracted_features))
            .where(Analysis.analysis_id == analysis_id)
        ).scalar_one_or_none()
        if analysis is None:
            logger.warning("Pipeline execute skipped: analysis_id=%s not found.", analysis_id)
            return None

        actor_user = db.execute(
            select(User).where(User.user_id == actor_user_id)
        ).scalar_one_or_none()
        if actor_user is None:
            logger.warning("Pipeline execute aborted: actor_user_id=%s not found.", actor_user_id)
            return None

        lock = _get_invention_lock(analysis.invention_id)
        async with lock:
            _active_in_process_runs.add(analysis.analysis_id)
            current_stage_tracker = "validating_documents"
            completed_stages = list(analysis.completed_stages or [])
            stage_results = dict(analysis.stage_results or {})
            warnings = list(analysis.warnings or [])
            options = dict(stage_results.get("options") or {})

            def _record_transition(stage_name: str) -> None:
                nonlocal current_stage_tracker
                current_stage_tracker = stage_name
                next_pct = max(int(analysis.progress_percent or 0), STAGE_PROGRESS[stage_name])
                analysis.status = "processing"
                analysis.current_stage = stage_name
                analysis.progress_percent = next_pct
                analysis.updated_at = _utcnow()
                db.commit()
                if on_stage_transition is not None:
                    on_stage_transition(stage_name, next_pct)

            def _mark_stage_done(stage_name: str, meta: dict[str, Any]) -> None:
                if stage_name not in completed_stages:
                    completed_stages.append(stage_name)
                stage_results[stage_name] = meta
                analysis.completed_stages = list(completed_stages)
                analysis.stage_results = dict(stage_results)
                analysis.warnings = list(dict.fromkeys(w for w in warnings if w))
                analysis.updated_at = _utcnow()
                db.commit()

            try:
                invention = get_owned_invention(db, analysis.invention_id, actor_user)
                completed_docs = [
                    d for d in (invention.documents or []) if d.extraction_status == "completed"
                ]
                failed_docs = [
                    d for d in (invention.documents or []) if d.extraction_status == "failed"
                ]

                # Stage 1: validating_documents (10%)
                if "validating_documents" in completed_stages:
                    current_stage_tracker = "validating_documents"
                    val_meta = dict(stage_results.get("validating_documents") or {})
                    val_meta["reused_on_retry"] = True
                    stage_results["validating_documents"] = val_meta
                    _, current_input_hash = analysis_service._build_input_bundle(
                        invention=invention,
                        completed_docs=completed_docs,
                        max_chars=cfg.ai_max_input_chars,
                    )
                else:
                    _record_transition("validating_documents")
                    if failed_docs:
                        warnings.append(
                            f"{len(failed_docs)} uploaded document(s) failed text extraction and were excluded from analysis."
                        )
                    _, current_input_hash = analysis_service._build_input_bundle(
                        invention=invention,
                        completed_docs=completed_docs,
                        max_chars=cfg.ai_max_input_chars,
                    )
                    analysis.input_hash = current_input_hash
                    _mark_stage_done(
                        "validating_documents",
                        {
                            "status": "completed",
                            "completed_documents": len(completed_docs),
                            "failed_documents": len(failed_docs),
                            "reused_on_retry": False,
                        },
                    )

                # Stage 2: extracting_features (30%)
                can_reuse_m4 = (
                    "extracting_features" in completed_stages
                    and bool(analysis.structured_extraction)
                    and len(analysis.extracted_features or []) > 0
                    and analysis.input_hash == current_input_hash
                )
                if can_reuse_m4:
                    current_stage_tracker = "extracting_features"
                    ext_meta = dict(stage_results.get("extracting_features") or {})
                    ext_meta["reused_on_retry"] = True
                    stage_results["extracting_features"] = ext_meta
                    analysis.stage_results = dict(stage_results)
                    db.commit()
                else:
                    _record_transition("extracting_features")
                    m4_resp = await analysis_service.run_feature_extraction_analysis(
                        db=db,
                        invention_id=invention.invention_id,
                        current_user=actor_user,
                        force_rerun=True,
                        settings=cfg,
                        target_analysis=analysis,
                    )
                    warnings.extend(m4_resp.warnings)
                    _mark_stage_done(
                        "extracting_features",
                        {
                            "status": "completed",
                            "feature_count": len(m4_resp.extracted_features),
                            "extraction_method": m4_resp.extraction_method,
                            "is_fallback": m4_resp.is_fallback,
                            "llm_provider_used": m4_resp.llm_provider_used,
                            "reused_on_retry": False,
                        },
                    )

                # Stage 3: discovering_prior_art (50%)
                reused_run_id_raw = (
                    dict(stage_results.get("discovering_prior_art") or {}).get("search_run_id")
                )
                reusable_run: InventionSearchRun | None = None
                if "discovering_prior_art" in completed_stages and reused_run_id_raw:
                    try:
                        run_uuid = uuid.UUID(str(reused_run_id_raw))
                        candidate_run = db.execute(
                            select(InventionSearchRun).where(
                                InventionSearchRun.search_run_id == run_uuid,
                                InventionSearchRun.invention_id == invention.invention_id,
                            )
                        ).scalar_one_or_none()
                        if candidate_run is not None and candidate_run.status in (
                            "completed",
                            "completed_with_warnings",
                        ):
                            reusable_run = candidate_run
                    except ValueError:
                        reusable_run = None

                if reusable_run is not None:
                    current_stage_tracker = "discovering_prior_art"
                    disc_meta = dict(stage_results.get("discovering_prior_art") or {})
                    disc_meta["reused_on_retry"] = True
                    stage_results["discovering_prior_art"] = disc_meta
                    analysis.stage_results = dict(stage_results)
                    db.commit()
                else:
                    _record_transition("discovering_prior_art")
                    disc_resp = await discovery_service.discover_prior_art(
                        db=db,
                        invention_id=invention.invention_id,
                        current_user=actor_user,
                        payload=DiscoverPriorArtRequest(),
                        settings=cfg,
                        analysis_override=analysis,
                    )
                    warnings.extend(disc_resp.warnings)
                    if disc_resp.status == "failed":
                        raise AppException(
                            code="DISCOVERY_STAGE_FAILED",
                            message=disc_resp.error_message
                            or "All enabled prior-art search providers failed or timed out.",
                            status_code=status.HTTP_502_BAD_GATEWAY,
                        )
                    _mark_stage_done(
                        "discovering_prior_art",
                        {
                            "status": disc_resp.status,
                            "search_run_id": str(disc_resp.search_run_id),
                            "total_sources_found": disc_resp.total_sources_found,
                            "reused_on_retry": False,
                        },
                    )

                # Stage 4: comparing_results (75%)
                can_reuse_m6 = False
                if "comparing_results" in completed_stages:
                    prior_comp_meta = dict(stage_results.get("comparing_results") or {})
                    if prior_comp_meta.get("status") == "completed":
                        can_reuse_m6 = True

                if can_reuse_m6:
                    current_stage_tracker = "comparing_results"
                    comp_meta = dict(stage_results.get("comparing_results") or {})
                    comp_meta["reused_on_retry"] = True
                    stage_results["comparing_results"] = comp_meta
                    analysis.stage_results = dict(stage_results)
                    db.commit()
                else:
                    _record_transition("comparing_results")
                    comp_resp = await comparison_service.run_invention_comparison(
                        db=db,
                        invention_id=invention.invention_id,
                        current_user=actor_user,
                        payload=CompareInventionRequest(force_rerun=True),
                        settings=cfg,
                        analysis_override=analysis,
                    )
                    warnings.extend(comp_resp.warnings)
                    _mark_stage_done(
                        "comparing_results",
                        {
                            "status": "completed",
                            "comparison_count": len(comp_resp.comparisons),
                            "gap_count": len(comp_resp.gaps),
                            "recommendation_count": len(comp_resp.recommendations),
                            "comparison_method": comp_resp.comparison_method,
                            "is_fallback": comp_resp.is_fallback,
                            "reused_on_retry": False,
                        },
                    )

                # Stage 5: generating_report (90% - optional)
                if analysis.generate_report:
                    _record_transition("generating_report")
                    rep_resp = report_service.generate_invention_report(
                        db=db,
                        invention_id=invention.invention_id,
                        current_user=actor_user,
                        payload=GenerateReportRequest(
                            force_regenerate=True,
                            include_appendix_urls=bool(options.get("include_appendix_urls", True)),
                        ),
                        settings=cfg,
                        analysis_override=analysis,
                    )
                    _mark_stage_done(
                        "generating_report",
                        {
                            "status": "completed",
                            "report_id": str(rep_resp.report_id),
                            "report_version": rep_resp.report_version,
                            "page_count": rep_resp.page_count,
                            "reused_on_retry": False,
                        },
                    )
                else:
                    stage_results["generating_report"] = {
                        "status": "skipped",
                        "reason": "generate_report=false",
                    }
                    analysis.stage_results = dict(stage_results)

                # Final Stage: completed (100%)
                if "completed" not in completed_stages:
                    completed_stages.append("completed")
                deduped_warnings = list(dict.fromkeys(w for w in warnings if w))
                fin_now = _utcnow()
                analysis.status = "completed_with_warnings" if deduped_warnings else "completed"
                analysis.current_stage = "completed"
                analysis.progress_percent = 100
                analysis.completed_stages = list(completed_stages)
                analysis.stage_results = dict(stage_results)
                analysis.warnings = deduped_warnings
                analysis.error_message = None
                analysis.completed_at = fin_now
                analysis.updated_at = fin_now
                db.add(
                    SystemLog(
                        user_id=actor_user.user_id,
                        level="WARNING" if deduped_warnings else "INFO",
                        module="pipeline_orchestrator",
                        message=(
                            f"Unified pipeline analysis_id={analysis.analysis_id} finished "
                            f"status='{analysis.status}', stages={len(completed_stages)}."
                        ),
                    )
                )
                db.commit()
                if on_stage_transition is not None:
                    on_stage_transition("completed", 100)
                return _to_status_response(analysis)

            except Exception as exc:
                logger.exception(
                    "Unified pipeline analysis_id=%s failed in stage=%s",
                    analysis_id,
                    current_stage_tracker,
                )
                db.rollback()
                # Re-attach / reload tracked record cleanly after rollback
                failed_row = db.execute(
                    select(Analysis).where(Analysis.analysis_id == analysis_id)
                ).scalar_one_or_none() or analysis

                safe_msg = _sanitize_error_message(current_stage_tracker, exc)
                fin_now = _utcnow()
                failed_row.status = "failed"
                failed_row.current_stage = current_stage_tracker
                failed_row.completed_stages = list(completed_stages)
                stage_results["failed_stage"] = current_stage_tracker
                stage_results[current_stage_tracker] = {
                    "status": "failed",
                    "error": safe_msg,
                }
                failed_row.stage_results = dict(stage_results)
                failed_row.warnings = list(dict.fromkeys(w for w in warnings if w))
                failed_row.error_message = safe_msg
                failed_row.completed_at = fin_now
                failed_row.updated_at = fin_now
                db.add(
                    SystemLog(
                        user_id=actor_user_id,
                        level="ERROR",
                        module="pipeline_orchestrator",
                        message=f"analysis_id={analysis_id} {safe_msg}",
                    )
                )
                db.commit()
                return _to_status_response(failed_row)
            finally:
                _active_in_process_runs.discard(analysis.analysis_id)

    @staticmethod
    def get_pipeline_status(
        db: Session,
        analysis_id: uuid.UUID,
        current_user: User,
        settings: Settings | None = None,
    ) -> PipelineStatusResponse:
        """Retrieve current pipeline stage progress and status with ownership/RBAC enforcement."""
        cfg = settings or get_settings()
        row = db.execute(
            select(Analysis)
            .options(selectinload(Analysis.invention))
            .where(Analysis.analysis_id == analysis_id)
        ).scalar_one_or_none()

        if row is None or row.invention is None:
            raise AppException(
                code="ANALYSIS_NOT_FOUND",
                message="Analysis record not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        _assert_access(row.invention.user_id, current_user)
        if row.execution_mode == "pipeline" and row.status in ACTIVE_PIPELINE_STATUSES:
            recover_stale_pipelines(db, invention_id=row.invention_id, settings=cfg)
            db.refresh(row)

        return _to_status_response(row)

    @staticmethod
    def list_analysis_history(
        db: Session,
        current_user: User,
        *,
        invention_id: uuid.UUID | None = None,
        status_filter: str | None = None,
        all_users: bool = False,
        user_id: uuid.UUID | None = None,
        limit: int = 20,
        offset: int = 0,
        settings: Settings | None = None,
    ) -> PipelineHistoryListResponse:
        """List user-scoped (or admin-filtered) analysis execution history with pagination."""
        cfg = settings or get_settings()

        if (all_users or user_id is not None) and current_user.role != "admin":
            raise AppException(
                code="FORBIDDEN",
                message="Only administrators can query another user's analysis history.",
                status_code=status.HTTP_403_FORBIDDEN,
            )

        if invention_id is not None:
            get_owned_invention(db, invention_id, current_user)

        recover_stale_pipelines(db, invention_id=invention_id, settings=cfg)

        stmt = (
            select(Analysis)
            .join(Invention, Analysis.invention_id == Invention.invention_id)
            .options(selectinload(Analysis.invention))
        )

        if current_user.role == "admin" and all_users:
            if user_id is not None:
                stmt = stmt.where(Invention.user_id == user_id)
        elif current_user.role == "admin" and user_id is not None:
            stmt = stmt.where(Invention.user_id == user_id)
        else:
            stmt = stmt.where(Invention.user_id == current_user.user_id)

        if invention_id is not None:
            stmt = stmt.where(Analysis.invention_id == invention_id)
        if status_filter is not None:
            stmt = stmt.where(Analysis.status == status_filter)

        all_matching = db.execute(
            stmt.order_by(Analysis.created_at.desc())
        ).scalars().all()
        total = len(all_matching)
        page_rows = all_matching[offset : offset + limit]

        items = [
            PipelineHistoryItem(
                analysis_id=r.analysis_id,
                invention_id=r.invention_id,
                invention_title=r.invention.title if r.invention else "Untitled Invention",
                invention_status=r.invention.status if r.invention else "draft",
                execution_mode=r.execution_mode,
                status=r.status,
                current_stage=r.current_stage,
                progress_percent=int(r.progress_percent or 0),
                generate_report=bool(r.generate_report),
                completed_stages=list(r.completed_stages or []),
                warnings=list(r.warnings or []),
                error_message=r.error_message,
                started_at=r.started_at,
                completed_at=r.completed_at,
                created_at=r.created_at,
                updated_at=r.updated_at or r.completed_at or r.created_at,
            )
            for r in page_rows
        ]
        return PipelineHistoryListResponse(
            items=items,
            total=total,
            limit=limit,
            offset=offset,
        )

    @staticmethod
    def prepare_retry(
        db: Session,
        analysis_id: uuid.UUID,
        current_user: User,
        settings: Settings | None = None,
    ) -> PipelineRetryResponse:
        """Validate eligibility and prepare a failed pipeline execution for resume or restart."""
        cfg = settings or get_settings()
        row = db.execute(
            select(Analysis)
            .options(
                selectinload(Analysis.invention).selectinload(Invention.documents),
                selectinload(Analysis.extracted_features),
            )
            .where(Analysis.analysis_id == analysis_id)
        ).scalar_one_or_none()

        if row is None or row.invention is None:
            raise AppException(
                code="ANALYSIS_NOT_FOUND",
                message="Analysis record not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        _assert_access(row.invention.user_id, current_user)
        recover_stale_pipelines(db, invention_id=row.invention_id, settings=cfg)
        db.refresh(row)

        if row.execution_mode != "pipeline":
            raise AppException(
                code="RETRY_NOT_ELIGIBLE",
                message="Only unified pipeline executions support pipeline retry.",
                status_code=status.HTTP_409_CONFLICT,
            )
        if row.status != "failed":
            raise AppException(
                code="RETRY_NOT_ELIGIBLE",
                message=(
                    f"Cannot retry analysis with status '{row.status}'. "
                    "Only failed pipeline executions may be retried."
                ),
                status_code=status.HTTP_409_CONFLICT,
                details={"current_status": row.status, "current_stage": row.current_stage},
            )

        # Prevent concurrent duplicate execution on the same invention
        other_active = db.execute(
            select(Analysis)
            .where(
                Analysis.invention_id == row.invention_id,
                Analysis.execution_mode == "pipeline",
                Analysis.status.in_(ACTIVE_PIPELINE_STATUSES),
                Analysis.analysis_id != row.analysis_id,
            )
            .limit(1)
        ).scalar_one_or_none()
        if other_active is not None:
            raise AppException(
                code="PIPELINE_ALREADY_ACTIVE",
                message="Another active pipeline is already running for this invention.",
                status_code=status.HTTP_409_CONFLICT,
                details={"active_analysis_id": str(other_active.analysis_id)},
            )

        prev_completed = list(row.completed_stages or [])
        stage_results = dict(row.stage_results or {})
        history = list(stage_results.get("execution_history") or [])
        history.append(
            {
                "attempt": int(stage_results.get("retry_count", 0)) + 1,
                "failed_stage": row.current_stage,
                "error_message": row.error_message,
                "completed_stages": prev_completed,
                "failed_at": (row.completed_at or _utcnow()).isoformat(),
            }
        )
        stage_results["execution_history"] = history
        stage_results["retry_count"] = int(stage_results.get("retry_count", 0)) + 1

        # Determine valid reusable stages scoped strictly to this invention & matching inputs
        completed_docs = [
            d for d in (row.invention.documents or []) if d.extraction_status == "completed"
        ]
        try:
            _, current_hash = analysis_service._build_input_bundle(
                invention=row.invention,
                completed_docs=completed_docs,
                max_chars=cfg.ai_max_input_chars,
            )
        except AppException:
            current_hash = None

        reused_stages: list[str] = []
        if (
            current_hash is not None
            and "validating_documents" in prev_completed
            and "extracting_features" in prev_completed
            and row.input_hash == current_hash
            and bool(row.structured_extraction)
            and len(row.extracted_features or []) > 0
        ):
            reused_stages.extend(["validating_documents", "extracting_features"])

            disc_run_id_raw = dict(stage_results.get("discovering_prior_art") or {}).get(
                "search_run_id"
            )
            if "discovering_prior_art" in prev_completed and disc_run_id_raw:
                try:
                    run_uuid = uuid.UUID(str(disc_run_id_raw))
                    run_row = db.execute(
                        select(InventionSearchRun).where(
                            InventionSearchRun.search_run_id == run_uuid,
                            InventionSearchRun.invention_id == row.invention_id,
                        )
                    ).scalar_one_or_none()
                    if run_row is not None and run_row.status in (
                        "completed",
                        "completed_with_warnings",
                    ):
                        reused_stages.append("discovering_prior_art")
                except ValueError:
                    pass

            if (
                "discovering_prior_art" in reused_stages
                and "comparing_results" in prev_completed
                and dict(stage_results.get("comparing_results") or {}).get("status") == "completed"
            ):
                reused_stages.append("comparing_results")

        if reused_stages:
            retry_mode = "resumed"
            next_stage = "comparing_results"
            expected_seq = ["validating_documents", "extracting_features", "discovering_prior_art", "comparing_results"]
            if row.generate_report:
                expected_seq.append("generating_report")
            for cand in expected_seq:
                if cand not in reused_stages:
                    next_stage = cand
                    break
            else:
                next_stage = "generating_report" if row.generate_report else "comparing_results"
            baseline_progress = STAGE_PROGRESS[reused_stages[-1]]
        else:
            retry_mode = "restarted"
            next_stage = "validating_documents"
            baseline_progress = 0

        now = _utcnow()
        row.status = "queued"
        row.current_stage = next_stage if retry_mode == "resumed" else "queued"
        row.progress_percent = baseline_progress
        row.completed_stages = reused_stages
        row.stage_results = stage_results
        row.error_message = None
        row.completed_at = None
        row.updated_at = now

        db.add(
            SystemLog(
                user_id=current_user.user_id,
                level="INFO",
                module="pipeline_orchestrator",
                message=(
                    f"Retry prepared for analysis_id={row.analysis_id}: "
                    f"mode={retry_mode}, from_stage={next_stage}, reused={reused_stages}."
                ),
            )
        )
        db.commit()
        db.refresh(row)

        return PipelineRetryResponse(
            analysis_id=row.analysis_id,
            invention_id=row.invention_id,
            retry_mode=retry_mode,  # type: ignore[arg-type]
            resumed_from_stage=next_stage,
            reused_stages=reused_stages,
            previous_attempts_count=len(history),
            status=row.status,
            current_stage=row.current_stage,
            progress_percent=row.progress_percent,
            completed_stages=list(row.completed_stages or []),
            updated_at=row.updated_at or now,
        )


async def run_pipeline_background_task(
    analysis_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    session_factory: Callable[[], Session],
    settings: Settings | None = None,
) -> None:
    """FastAPI BackgroundTasks entrypoint executing the pipeline with an isolated DB session."""
    db = session_factory()
    try:
        await AnalysisOrchestrator.execute_pipeline(
            db=db,
            analysis_id=analysis_id,
            actor_user_id=actor_user_id,
            settings=settings,
        )
    finally:
        db.close()
