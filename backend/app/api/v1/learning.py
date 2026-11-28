"""M8.2 Learn IPR API endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.learning import (
    BookmarkDeleteResponse,
    BookmarkItemResponse,
    BookmarkListResponse,
    CreateBookmarkRequest,
    LearningCategoryListResponse,
    LearningProgressItemResponse,
    LearningProgressListResponse,
    LearningTopicDetailResponse,
    LearningTopicListResponse,
    TopicLevelLiteral,
    UpdateLearningProgressRequest,
)
from app.services import learning_service

router = APIRouter(prefix="/learning", tags=["Learn IPR"])


@router.get(
    "/topics",
    response_model=LearningTopicListResponse,
    status_code=status.HTTP_200_OK,
    summary="List curated Learn IPR topics with search, filters, and user reading progress",
)
async def list_topics(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    q: Annotated[str | None, Query(max_length=120)] = None,
    category: Annotated[str | None, Query(max_length=80)] = None,
    level: Annotated[TopicLevelLiteral | None, Query()] = None,
) -> LearningTopicListResponse:
    return learning_service.list_learning_topics(
        db=db, current_user=current_user, q=q, category=category, level=level
    )


@router.get(
    "/topics/{slug}",
    response_model=LearningTopicDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Get full educational content, authoritative sources, and related topics for a slug",
)
async def get_topic_detail(
    slug: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> LearningTopicDetailResponse:
    return learning_service.get_learning_topic_by_slug(
        db=db, slug=slug, current_user=current_user
    )


@router.get(
    "/categories",
    response_model=LearningCategoryListResponse,
    status_code=status.HTTP_200_OK,
    summary="List Learn IPR topic categories",
)
async def list_categories(
    _current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> LearningCategoryListResponse:
    return learning_service.list_learning_categories(db=db)


@router.get(
    "/progress",
    response_model=LearningProgressListResponse,
    status_code=status.HTTP_200_OK,
    summary="List authenticated user's learning progress and recently viewed topics",
)
async def get_my_progress(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> LearningProgressListResponse:
    return learning_service.list_user_learning_progress(db=db, current_user=current_user)


@router.post(
    "/progress",
    response_model=LearningProgressItemResponse,
    status_code=status.HTTP_200_OK,
    summary="Update authenticated user's reading progress on a topic",
)
async def update_my_progress(
    payload: UpdateLearningProgressRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> LearningProgressItemResponse:
    return learning_service.upsert_learning_progress(
        db=db, current_user=current_user, payload=payload
    )


@router.post(
    "/bookmarks",
    response_model=BookmarkItemResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Bookmark a learning topic for the authenticated user",
)
async def add_bookmark(
    payload: CreateBookmarkRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> BookmarkItemResponse:
    return learning_service.create_bookmark(
        db=db, current_user=current_user, payload=payload
    )


@router.get(
    "/bookmarks",
    response_model=BookmarkListResponse,
    status_code=status.HTTP_200_OK,
    summary="List authenticated user's bookmarked topics",
)
async def list_bookmarks(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> BookmarkListResponse:
    return learning_service.list_user_bookmarks(db=db, current_user=current_user)


@router.delete(
    "/bookmarks/{topic_id}",
    response_model=BookmarkDeleteResponse,
    status_code=status.HTTP_200_OK,
    summary="Remove a topic bookmark owned by the authenticated user",
)
async def remove_bookmark(
    topic_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> BookmarkDeleteResponse:
    return learning_service.delete_bookmark(
        db=db, topic_id=topic_id, current_user=current_user
    )
