"""Pydantic v2 schemas for M8.2 Learn IPR topics, user progress, and bookmarks."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

TopicLevelLiteral = Literal["beginner", "intermediate", "advanced"]
ProgressStatusLiteral = Literal["not_started", "in_progress", "completed"]


class AuthoritativeSourceRef(BaseModel):
    """Official or educational reference attribution attached to a topic."""

    source_title: str
    url: str
    last_reviewed: str | None = None
    verification_status: Literal["official_guidance", "introductory_educational"] = (
        "official_guidance"
    )


class TopicContentSection(BaseModel):
    """Structured reading section within a Learn IPR topic."""

    heading: str
    body: str
    key_points: list[str] = Field(default_factory=list)


class LearningTopicSummary(BaseModel):
    """Topic card payload combined with the authenticated user's progress & bookmark flags."""

    model_config = ConfigDict(from_attributes=True)

    topic_id: uuid.UUID
    slug: str
    title: str
    category: str
    level: TopicLevelLiteral
    summary: str
    estimated_read_minutes: int
    progress_status: ProgressStatusLiteral = "not_started"
    progress_percent: int = 0
    is_bookmarked: bool = False
    last_viewed_at: datetime | None = None


class LearningTopicListResponse(BaseModel):
    """Filtered topic list plus authenticated user's learning summary."""

    items: list[LearningTopicSummary] = Field(default_factory=list)
    total: int
    total_topics: int
    completed_count: int
    in_progress_count: int
    bookmarked_count: int
    recently_viewed: list[LearningTopicSummary] = Field(default_factory=list)
    educational_disclaimer: str


class LearningTopicDetailResponse(LearningTopicSummary):
    """Full topic reading view with structured sections, sources, and related topics."""

    content_sections: list[TopicContentSection] = Field(default_factory=list)
    authoritative_sources: list[AuthoritativeSourceRef] = Field(default_factory=list)
    related_topics: list[LearningTopicSummary] = Field(default_factory=list)
    educational_disclaimer: str


class LearningCategoryItem(BaseModel):
    """Category summary card with topic count."""

    category: str
    topic_count: int
    levels: list[TopicLevelLiteral] = Field(default_factory=list)


class LearningCategoryListResponse(BaseModel):
    """Available Learn IPR categories."""

    items: list[LearningCategoryItem] = Field(default_factory=list)
    total: int


class UpdateLearningProgressRequest(BaseModel):
    """Upsert authenticated user's progress for a topic (identified by topic_id or slug)."""

    topic_id: uuid.UUID | None = None
    slug: str | None = None
    status: ProgressStatusLiteral = "in_progress"
    progress_percent: int = Field(default=50, ge=0, le=100)

    @model_validator(mode="after")
    def require_identifier(self) -> "UpdateLearningProgressRequest":
        if self.topic_id is None and not (self.slug and self.slug.strip()):
            raise ValueError("Either topic_id or slug must be provided.")
        return self


class LearningProgressItemResponse(BaseModel):
    """User-specific reading progress entry joined with topic metadata."""

    progress_id: uuid.UUID
    topic_id: uuid.UUID
    slug: str
    title: str
    category: str
    level: TopicLevelLiteral
    status: ProgressStatusLiteral
    progress_percent: int
    last_viewed_at: datetime
    completed_at: datetime | None = None


class LearningProgressListResponse(BaseModel):
    """User's learning progress and recently viewed items."""

    items: list[LearningProgressItemResponse] = Field(default_factory=list)
    total: int


class CreateBookmarkRequest(BaseModel):
    """Bookmark a topic by topic_id or slug."""

    topic_id: uuid.UUID | None = None
    slug: str | None = None

    @model_validator(mode="after")
    def require_identifier(self) -> "CreateBookmarkRequest":
        if self.topic_id is None and not (self.slug and self.slug.strip()):
            raise ValueError("Either topic_id or slug must be provided.")
        return self


class BookmarkItemResponse(BaseModel):
    """User-specific bookmarked topic entry."""

    bookmark_id: uuid.UUID
    topic_id: uuid.UUID
    slug: str
    title: str
    category: str
    level: TopicLevelLiteral
    summary: str
    created_at: datetime


class BookmarkListResponse(BaseModel):
    """Authenticated user's saved bookmarks."""

    items: list[BookmarkItemResponse] = Field(default_factory=list)
    total: int


class BookmarkDeleteResponse(BaseModel):
    """Confirmation of removing a bookmark."""

    topic_id: uuid.UUID
    deleted: bool = True
    message: str = "Bookmark removed."
