"""M6 Semantic Similarity, Comparison, Gap Detection & Recommendation API endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Body, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.comparison import (
    CompareInventionRequest,
    CompareRunResponse,
    ComparisonDetailResponse,
    ComparisonListResponse,
    GapListResponse,
    RecommendationListResponse,
)
from app.services import comparison_service

router = APIRouter(tags=["Similarity, Comparison & Gaps"])


@router.post(
    "/inventions/{invention_id}/compare",
    response_model=CompareRunResponse,
    status_code=status.HTTP_200_OK,
    summary="Compare an invention against discovered prior art and detect technical documentation gaps",
)
async def compare_invention(
    invention_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    payload: CompareInventionRequest | None = Body(default=None),
) -> CompareRunResponse:
    return await comparison_service.run_invention_comparison(
        db=db,
        invention_id=invention_id,
        current_user=current_user,
        payload=payload,
    )


@router.get(
    "/inventions/{invention_id}/comparisons",
    response_model=ComparisonListResponse,
    status_code=status.HTTP_200_OK,
    summary="List persisted prior-art comparisons for an invention",
)
async def list_invention_comparisons(
    invention_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ComparisonListResponse:
    return comparison_service.list_invention_comparisons(
        db=db,
        invention_id=invention_id,
        current_user=current_user,
    )


@router.get(
    "/comparisons/{comparison_id}",
    response_model=ComparisonDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Get full feature-level comparison and verified source evidence for one comparison",
)
async def get_comparison_detail(
    comparison_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ComparisonDetailResponse:
    return comparison_service.get_comparison_detail(
        db=db,
        comparison_id=comparison_id,
        current_user=current_user,
    )


@router.get(
    "/inventions/{invention_id}/gaps",
    response_model=GapListResponse,
    status_code=status.HTTP_200_OK,
    summary="List detected technical documentation gaps for an invention",
)
async def list_invention_gaps(
    invention_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> GapListResponse:
    return comparison_service.list_invention_gaps(
        db=db,
        invention_id=invention_id,
        current_user=current_user,
    )


@router.get(
    "/inventions/{invention_id}/recommendations",
    response_model=RecommendationListResponse,
    status_code=status.HTTP_200_OK,
    summary="List practical technical documentation and research recommendations for an invention",
)
async def list_invention_recommendations(
    invention_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> RecommendationListResponse:
    return comparison_service.list_invention_recommendations(
        db=db,
        invention_id=invention_id,
        current_user=current_user,
    )
