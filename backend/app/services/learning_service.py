"""M8.2 Learn IPR service: curated topics, search/categories, user-scoped progress & bookmarks."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.data.learn_ipr_topics import CURATED_LEARNING_TOPICS, LEARN_IPR_DISCLAIMER
from app.models.m8 import LearningBookmark, LearningProgress, LearningTopic
from app.models.user import User
from app.schemas.learning import (
    AuthoritativeSourceRef,
    BookmarkDeleteResponse,
    BookmarkItemResponse,
    BookmarkListResponse,
    CreateBookmarkRequest,
    LearningCategoryItem,
    LearningCategoryListResponse,
    LearningProgressItemResponse,
    LearningProgressListResponse,
    LearningTopicDetailResponse,
    LearningTopicListResponse,
    LearningTopicSummary,
    TopicContentSection,
    UpdateLearningProgressRequest,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def ensure_learning_topics_seeded(db: Session) -> list[LearningTopic]:
    """Ensure curated official-source Learn IPR topics exist without duplicating slugs."""
    existing = db.execute(
        select(LearningTopic).order_by(LearningTopic.sort_order.asc())
    ).scalars().all()
    if len(existing) >= len(CURATED_LEARNING_TOPICS):
        return list(existing)

    existing_slugs = {t.slug for t in existing}
    added = False
    for raw in CURATED_LEARNING_TOPICS:
        if raw["slug"] in existing_slugs:
            continue
        row = LearningTopic(
            slug=raw["slug"],
            title=raw["title"],
            category=raw["category"],
            level=raw["level"],
            summary=raw["summary"],
            content_sections=raw["content_sections"],
            estimated_read_minutes=raw["estimated_read_minutes"],
            authoritative_sources=raw["authoritative_sources"],
            related_topic_slugs=raw.get("related_topic_slugs") or [],
            sort_order=raw["sort_order"],
            is_published=True,
        )
        db.add(row)
        added = True

    if added:
        db.commit()

    return list(
        db.execute(
            select(LearningTopic)
            .where(LearningTopic.is_published.is_(True))
            .order_by(LearningTopic.sort_order.asc())
        ).scalars().all()
    )


def _to_topic_summary(
    topic: LearningTopic,
    progress: LearningProgress | None,
    bookmarked_ids: set[uuid.UUID],
) -> LearningTopicSummary:
    return LearningTopicSummary(
        topic_id=topic.topic_id,
        slug=topic.slug,
        title=topic.title,
        category=topic.category,
        level=topic.level,  # type: ignore[arg-type]
        summary=topic.summary,
        estimated_read_minutes=topic.estimated_read_minutes,
        progress_status=(progress.status if progress else "not_started"),  # type: ignore[arg-type]
        progress_percent=(progress.progress_percent if progress else 0),
        is_bookmarked=(topic.topic_id in bookmarked_ids),
        last_viewed_at=(progress.last_viewed_at if progress else None),
    )


def _load_user_learning_maps(
    db: Session, user_id: uuid.UUID
) -> tuple[dict[uuid.UUID, LearningProgress], set[uuid.UUID]]:
    progress_rows = db.execute(
        select(LearningProgress).where(LearningProgress.user_id == user_id)
    ).scalars().all()
    bookmark_rows = db.execute(
        select(LearningBookmark).where(LearningBookmark.user_id == user_id)
    ).scalars().all()
    return (
        {p.topic_id: p for p in progress_rows},
        {b.topic_id for b in bookmark_rows},
    )


def list_learning_topics(
    db: Session,
    *,
    current_user: User,
    q: str | None = None,
    category: str | None = None,
    level: str | None = None,
) -> LearningTopicListResponse:
    """List educational topics with search/category/level filters and user progress."""
    all_topics = ensure_learning_topics_seeded(db)
    progress_map, bookmarked_ids = _load_user_learning_maps(db, current_user.user_id)

    filtered: list[LearningTopic] = []
    q_norm = q.strip().lower() if q and q.strip() else None
    cat_norm = category.strip().lower() if category and category.strip() else None
    lvl_norm = level.strip().lower() if level and level.strip() else None

    for topic in all_topics:
        if cat_norm and topic.category.lower() != cat_norm:
            continue
        if lvl_norm and topic.level.lower() != lvl_norm:
            continue
        if q_norm:
            haystack = f"{topic.title} {topic.summary} {topic.category}".lower()
            if q_norm not in haystack:
                continue
        filtered.append(topic)

    items = [
        _to_topic_summary(t, progress_map.get(t.topic_id), bookmarked_ids)
        for t in filtered
    ]

    topic_by_id = {t.topic_id: t for t in all_topics}
    recent_progress = sorted(
        progress_map.values(),
        key=lambda p: p.last_viewed_at,
        reverse=True,
    )[:4]
    recently_viewed = [
        _to_topic_summary(topic_by_id[p.topic_id], p, bookmarked_ids)
        for p in recent_progress
        if p.topic_id in topic_by_id
    ]

    completed_count = sum(1 for p in progress_map.values() if p.status == "completed")
    in_progress_count = sum(
        1 for p in progress_map.values() if p.status == "in_progress"
    )

    return LearningTopicListResponse(
        items=items,
        total=len(items),
        total_topics=len(all_topics),
        completed_count=completed_count,
        in_progress_count=in_progress_count,
        bookmarked_count=len(bookmarked_ids),
        recently_viewed=recently_viewed,
        educational_disclaimer=LEARN_IPR_DISCLAIMER,
    )


def get_learning_topic_by_slug(
    db: Session,
    *,
    slug: str,
    current_user: User,
) -> LearningTopicDetailResponse:
    """Return full curated topic detail, authoritative citations, and related topics."""
    all_topics = ensure_learning_topics_seeded(db)
    topic = next((t for t in all_topics if t.slug == slug), None)
    if topic is None:
        raise AppException(
            code="LEARNING_TOPIC_NOT_FOUND",
            message="Requested learning topic was not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    progress_map, bookmarked_ids = _load_user_learning_maps(db, current_user.user_id)
    summary_obj = _to_topic_summary(topic, progress_map.get(topic.topic_id), bookmarked_ids)

    by_slug = {t.slug: t for t in all_topics}
    related: list[LearningTopicSummary] = []
    for rel_slug in topic.related_topic_slugs or []:
        rel = by_slug.get(str(rel_slug))
        if rel is not None:
            related.append(
                _to_topic_summary(rel, progress_map.get(rel.topic_id), bookmarked_ids)
            )

    return LearningTopicDetailResponse(
        **summary_obj.model_dump(),
        content_sections=[
            TopicContentSection.model_validate(sec) for sec in (topic.content_sections or [])
        ],
        authoritative_sources=[
            AuthoritativeSourceRef.model_validate(src)
            for src in (topic.authoritative_sources or [])
        ],
        related_topics=related,
        educational_disclaimer=LEARN_IPR_DISCLAIMER,
    )


def list_learning_categories(db: Session) -> LearningCategoryListResponse:
    """Summarize available Learn IPR categories."""
    topics = ensure_learning_topics_seeded(db)
    grouped: dict[str, list[LearningTopic]] = {}
    for t in topics:
        grouped.setdefault(t.category, []).append(t)

    items: list[LearningCategoryItem] = []
    for cat, cat_topics in grouped.items():
        levels = list(dict.fromkeys(t.level for t in cat_topics))
        items.append(
            LearningCategoryItem(
                category=cat,
                topic_count=len(cat_topics),
                levels=levels,  # type: ignore[arg-type]
            )
        )
    return LearningCategoryListResponse(items=items, total=len(items))


def _resolve_topic(
    db: Session,
    topic_id: uuid.UUID | None,
    slug: str | None,
) -> LearningTopic:
    all_topics = ensure_learning_topics_seeded(db)
    found = None
    if topic_id is not None:
        found = next((t for t in all_topics if t.topic_id == topic_id), None)
    elif slug:
        found = next((t for t in all_topics if t.slug == slug.strip()), None)

    if found is None:
        raise AppException(
            code="LEARNING_TOPIC_NOT_FOUND",
            message="Learning topic not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return found


def list_user_learning_progress(
    db: Session, current_user: User
) -> LearningProgressListResponse:
    """List only the authenticated user's learning progress and recently viewed topics."""
    all_topics = ensure_learning_topics_seeded(db)
    by_id = {t.topic_id: t for t in all_topics}
    rows = db.execute(
        select(LearningProgress)
        .where(LearningProgress.user_id == current_user.user_id)
        .order_by(LearningProgress.last_viewed_at.desc())
    ).scalars().all()

    items: list[LearningProgressItemResponse] = []
    for row in rows:
        t = row.topic or by_id.get(row.topic_id)
        if t is None:
            continue
        items.append(
            LearningProgressItemResponse(
                progress_id=row.progress_id,
                topic_id=row.topic_id,
                slug=t.slug,
                title=t.title,
                category=t.category,
                level=t.level,  # type: ignore[arg-type]
                status=row.status,  # type: ignore[arg-type]
                progress_percent=row.progress_percent,
                last_viewed_at=row.last_viewed_at,
                completed_at=row.completed_at,
            )
        )
    return LearningProgressListResponse(items=items, total=len(items))


def upsert_learning_progress(
    db: Session,
    *,
    current_user: User,
    payload: UpdateLearningProgressRequest,
) -> LearningProgressItemResponse:
    """Create or update reading progress exclusively for the authenticated user."""
    topic = _resolve_topic(db, payload.topic_id, payload.slug)
    now = _utcnow()
    eff_status = payload.status
    eff_pct = payload.progress_percent
    if eff_status == "completed" or eff_pct == 100:
        eff_status = "completed"
        eff_pct = 100
    elif eff_status == "not_started":
        eff_pct = 0

    existing = db.execute(
        select(LearningProgress).where(
            LearningProgress.user_id == current_user.user_id,
            LearningProgress.topic_id == topic.topic_id,
        )
    ).scalar_one_or_none()

    if existing is None:
        row = LearningProgress(
            user_id=current_user.user_id,
            topic_id=topic.topic_id,
            status=eff_status,
            progress_percent=eff_pct,
            last_viewed_at=now,
            completed_at=(now if eff_status == "completed" else None),
        )
        row.topic = topic
        db.add(row)
    else:
        row = existing
        row.status = eff_status
        row.progress_percent = eff_pct
        row.last_viewed_at = now
        if eff_status == "completed" and row.completed_at is None:
            row.completed_at = now
        elif eff_status != "completed":
            row.completed_at = None
        db.add(row)

    db.commit()
    db.refresh(row)
    return LearningProgressItemResponse(
        progress_id=row.progress_id,
        topic_id=topic.topic_id,
        slug=topic.slug,
        title=topic.title,
        category=topic.category,
        level=topic.level,  # type: ignore[arg-type]
        status=row.status,  # type: ignore[arg-type]
        progress_percent=row.progress_percent,
        last_viewed_at=row.last_viewed_at,
        completed_at=row.completed_at,
    )


def create_bookmark(
    db: Session,
    *,
    current_user: User,
    payload: CreateBookmarkRequest,
) -> BookmarkItemResponse:
    """Bookmark a topic for the authenticated user idempotently."""
    topic = _resolve_topic(db, payload.topic_id, payload.slug)
    existing = db.execute(
        select(LearningBookmark).where(
            LearningBookmark.user_id == current_user.user_id,
            LearningBookmark.topic_id == topic.topic_id,
        )
    ).scalar_one_or_none()

    if existing is not None:
        return BookmarkItemResponse(
            bookmark_id=existing.bookmark_id,
            topic_id=topic.topic_id,
            slug=topic.slug,
            title=topic.title,
            category=topic.category,
            level=topic.level,  # type: ignore[arg-type]
            summary=topic.summary,
            created_at=existing.created_at,
        )

    bm = LearningBookmark(user_id=current_user.user_id, topic_id=topic.topic_id)
    bm.topic = topic
    db.add(bm)
    db.commit()
    db.refresh(bm)
    return BookmarkItemResponse(
        bookmark_id=bm.bookmark_id,
        topic_id=topic.topic_id,
        slug=topic.slug,
        title=topic.title,
        category=topic.category,
        level=topic.level,  # type: ignore[arg-type]
        summary=topic.summary,
        created_at=bm.created_at,
    )


def list_user_bookmarks(db: Session, current_user: User) -> BookmarkListResponse:
    """List only the authenticated user's bookmarked topics."""
    all_topics = ensure_learning_topics_seeded(db)
    by_id = {t.topic_id: t for t in all_topics}
    rows = db.execute(
        select(LearningBookmark)
        .where(LearningBookmark.user_id == current_user.user_id)
        .order_by(LearningBookmark.created_at.desc())
    ).scalars().all()

    items: list[BookmarkItemResponse] = []
    for row in rows:
        t = row.topic or by_id.get(row.topic_id)
        if t is None:
            continue
        items.append(
            BookmarkItemResponse(
                bookmark_id=row.bookmark_id,
                topic_id=t.topic_id,
                slug=t.slug,
                title=t.title,
                category=t.category,
                level=t.level,  # type: ignore[arg-type]
                summary=t.summary,
                created_at=row.created_at,
            )
        )
    return BookmarkListResponse(items=items, total=len(items))


def delete_bookmark(
    db: Session,
    *,
    topic_id: uuid.UUID,
    current_user: User,
) -> BookmarkDeleteResponse:
    """Delete a bookmark belonging solely to the authenticated user."""
    existing = db.execute(
        select(LearningBookmark).where(
            LearningBookmark.user_id == current_user.user_id,
            LearningBookmark.topic_id == topic_id,
        )
    ).scalar_one_or_none()

    if existing is None:
        raise AppException(
            code="BOOKMARK_NOT_FOUND",
            message="Bookmark not found for your account.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    db.delete(existing)
    db.commit()
    return BookmarkDeleteResponse(topic_id=topic_id)
