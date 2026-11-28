"""M4 AI / NLP feature extraction and analysis endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated, Callable

from fastapi import APIRouter, BackgroundTasks, Body, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import SessionLocal, get_db
from app.models.user import User
from app.schemas.analysis import (
    AnalysisListResponse,
    AnalysisResponse,
    AnalyzeInventionRequest,
    ExtractedFeatureListResponse,
    PipelineHistoryListResponse,
    PipelineRetryResponse,
    PipelineStartRequest,
    PipelineStartResponse,
    PipelineStatusResponse,
)
from app.services import analysis_service
from app.services.analysis_orchestrator import (
    AnalysisOrchestrator,
    run_pipeline_background_task,
)

router = APIRouter(tags=["AI Analysis & Async Pipeline"])


def get_pipeline_session_factory() -> Callable[[], Session]:
    """Return SQLAlchemy session factory for background pipeline execution."""
    return SessionLocal


@router.post(
    "/inventions/{invention_id}/analyze",
    response_model=AnalysisResponse,
    status_code=status.HTTP_200_OK,
    summary="Run (or reuse matching) AI/deterministic technical feature extraction for an invention",
)
async def analyze_invention(
    invention_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    payload: AnalyzeInventionRequest | None = Body(default=None),
) -> AnalysisResponse:
    force_rerun = payload.force_rerun if payload is not None else False
    return await analysis_service.run_feature_extraction_analysis(
        db=db,
        invention_id=invention_id,
        current_user=current_user,
        force_rerun=force_rerun,
    )


@router.get(
    "/inventions/{invention_id}/analyses",
    response_model=AnalysisListResponse,
    status_code=status.HTTP_200_OK,
    summary="List analyses for an invention",
)
async def list_invention_analyses(
    invention_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> AnalysisListResponse:
    return analysis_service.list_invention_analyses(
        db=db, invention_id=invention_id, current_user=current_user
    )


@router.get(
    "/analyses/{analysis_id}",
    response_model=AnalysisResponse,
    status_code=status.HTTP_200_OK,
    summary="Get full extracted structured analysis details",
)
async def get_analysis(
    analysis_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> AnalysisResponse:
    return analysis_service.get_analysis_detail(
        db=db, analysis_id=analysis_id, current_user=current_user
    )


@router.get(
    "/analyses/{analysis_id}/features",
    response_model=ExtractedFeatureListResponse,
    status_code=status.HTTP_200_OK,
    summary="Get extracted technical features for an analysis",
)
async def get_analysis_features(
    analysis_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ExtractedFeatureListResponse:
    return analysis_service.get_analysis_features(
        db=db, analysis_id=analysis_id, current_user=current_user
    )


# ---------------------------------------------------------------------------
# M9.1 Unified Asynchronous Analysis Pipeline Endpoints
# ---------------------------------------------------------------------------


@router.post(
    "/analyses",
    response_model=PipelineStartResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Start unified async research pipeline (M4 -> M5 -> M6 -> optional M7)",
    description=(
        "Creates a persistent PostgreSQL analysis execution record and starts the M4->M5->M6->M7 "
        "workflow asynchronously via in-process FastAPI BackgroundTasks with per-stage persistence "
        "and stale-job recovery."
    ),
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Not authorized to run analysis on this invention"},
        404: {"description": "Invention not found"},
        409: {"description": "An active analysis pipeline is already queued or running"},
    },
)
async def start_analysis_pipeline(
    payload: PipelineStartRequest,
    background_tasks: BackgroundTasks,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    session_factory: Annotated[Callable[[], Session], Depends(get_pipeline_session_factory)],
) -> PipelineStartResponse:
    started = AnalysisOrchestrator.start_pipeline(
        db=db,
        current_user=current_user,
        payload=payload,
    )
    background_tasks.add_task(
        run_pipeline_background_task,
        started.analysis_id,
        current_user.user_id,
        session_factory,
    )
    return started


@router.get(
    "/analyses",
    response_model=PipelineHistoryListResponse,
    status_code=status.HTTP_200_OK,
    summary="List authenticated user's analysis history (with admin filter support)",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Forbidden cross-user filter requested by non-admin"},
    },
)
async def list_analysis_history(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    invention_id: Annotated[uuid.UUID | None, Query()] = None,
    status_filter: Annotated[str | None, Query(alias="status", max_length=30)] = None,
    all_users: Annotated[bool, Query()] = False,
    user_id: Annotated[uuid.UUID | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PipelineHistoryListResponse:
    return AnalysisOrchestrator.list_analysis_history(
        db=db,
        current_user=current_user,
        invention_id=invention_id,
        status_filter=status_filter,
        all_users=all_users,
        user_id=user_id,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/analyses/{analysis_id}/status",
    response_model=PipelineStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Get live stage progress, completed stages, warnings, and errors for an analysis",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Not authorized to inspect this analysis"},
        404: {"description": "Analysis not found"},
    },
)
async def get_analysis_pipeline_status(
    analysis_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> PipelineStatusResponse:
    return AnalysisOrchestrator.get_pipeline_status(
        db=db,
        analysis_id=analysis_id,
        current_user=current_user,
    )


@router.post(
    "/analyses/{analysis_id}/retry",
    response_model=PipelineRetryResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Retry or resume a failed unified analysis pipeline execution",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Not authorized to retry this analysis"},
        404: {"description": "Analysis not found"},
        409: {"description": "Execution is not eligible for retry or another run is active"},
    },
)
async def retry_analysis_pipeline(
    analysis_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    session_factory: Annotated[Callable[[], Session], Depends(get_pipeline_session_factory)],
) -> PipelineRetryResponse:
    retried = AnalysisOrchestrator.prepare_retry(
        db=db,
        analysis_id=analysis_id,
        current_user=current_user,
    )
    background_tasks.add_task(
        run_pipeline_background_task,
        retried.analysis_id,
        current_user.user_id,
        session_factory,
    )
    return retried
