"""Pydantic v2 schemas for M8.3 Support Center tickets and threaded replies."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

TicketCategoryLiteral = Literal[
    "Account",
    "Invention Submission",
    "AI Analysis",
    "Prior-Art Discovery",
    "Similarity Comparison",
    "PDF Reports",
    "Technical Issue",
    "Other",
]
TicketPriorityLiteral = Literal["low", "medium", "high", "urgent"]
TicketStatusLiteral = Literal[
    "Open",
    "In Progress",
    "Waiting for User",
    "Resolved",
    "Closed",
]


class CreateSupportTicketRequest(BaseModel):
    """User request to create a support ticket."""

    subject: str = Field(..., min_length=4, max_length=250)
    description: str = Field(..., min_length=10, max_length=6000)
    category: TicketCategoryLiteral = "Other"
    priority: TicketPriorityLiteral = "medium"

    @field_validator("subject", "description")
    @classmethod
    def strip_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank.")
        return cleaned


class SupportMessageCreateRequest(BaseModel):
    """Reply message on an existing support ticket."""

    body: str = Field(..., min_length=1, max_length=6000)
    status: TicketStatusLiteral | None = None

    @field_validator("body")
    @classmethod
    def strip_body(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Message body cannot be blank.")
        return cleaned


class AdminUpdateTicketRequest(BaseModel):
    """Administrator update to ticket status, priority, or assignment."""

    status: TicketStatusLiteral | None = None
    priority: TicketPriorityLiteral | None = None
    assigned_admin_id: uuid.UUID | None = None


class SupportMessageResponse(BaseModel):
    """Single message or attachment in a support conversation thread."""

    model_config = ConfigDict(from_attributes=True)

    message_id: uuid.UUID
    ticket_id: uuid.UUID
    sender_user_id: uuid.UUID | None = None
    sender_name: str | None = None
    sender_role: Literal["user", "admin"]
    body: str
    attachment_file_name: str | None = None
    attachment_mime_type: str | None = None
    attachment_size_bytes: int | None = None
    created_at: datetime


class SupportTicketSummary(BaseModel):
    """Support ticket summary card without leaking another user's data."""

    model_config = ConfigDict(from_attributes=True)

    ticket_id: uuid.UUID
    ticket_number: str
    user_id: uuid.UUID
    user_name: str | None = None
    user_email: str | None = None
    assigned_admin_id: uuid.UUID | None = None
    assigned_admin_name: str | None = None
    subject: str
    description: str
    category: TicketCategoryLiteral
    priority: TicketPriorityLiteral
    status: TicketStatusLiteral
    message_count: int = 0
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None = None


class SupportTicketDetailResponse(SupportTicketSummary):
    """Full support ticket including ordered conversation messages."""

    messages: list[SupportMessageResponse] = Field(default_factory=list)


class SupportTicketListResponse(BaseModel):
    """Paginated support ticket list."""

    items: list[SupportTicketSummary] = Field(default_factory=list)
    total: int
    limit: int
    offset: int
