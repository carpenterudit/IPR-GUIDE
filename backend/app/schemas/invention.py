"""Pydantic v2 schemas for invention submissions and document processing (M3)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

InventionStatus = Literal["draft", "submitted", "archived"]
ExtractionStatus = Literal["pending", "processing", "completed", "failed"]


def _clean_string_list(values: list[str] | None, item_max_len: int) -> list[str] | None:
    if values is None:
        return None
    cleaned: list[str] = []
    seen: set[str] = set()
    for raw in values:
        item = raw.strip()
        if not item:
            continue
        if len(item) > item_max_len:
            raise ValueError(f"List item exceeds maximum length of {item_max_len} characters.")
        lowered = item.lower()
        if lowered not in seen:
            seen.add(lowered)
            cleaned.append(item)
    return cleaned


class InventorInfoSchema(BaseModel):
    """Structured inventor metadata attached to an invention submission."""

    primary_inventor: str | None = Field(default=None, max_length=120)
    co_inventors: list[str] = Field(default_factory=list, max_length=20)
    contact_email: EmailStr | None = None
    affiliation: str | None = Field(default=None, max_length=160)

    @field_validator("co_inventors")
    @classmethod
    def clean_co_inventors(cls, values: list[str]) -> list[str]:
        return _clean_string_list(values, 120) or []


class InventionCreateRequest(BaseModel):
    """Invention creation payload supporting draft or submitted state."""

    title: str = Field(..., min_length=3, max_length=250)
    technical_field: str | None = Field(default=None, max_length=120)
    problem_statement: str | None = Field(default=None, max_length=10000)
    proposed_solution: str | None = Field(default=None, max_length=15000)
    description: str | None = Field(default=None, max_length=50000)
    key_features: list[str] | None = Field(default=None, max_length=30)
    advantages: str | None = Field(default=None, max_length=10000)
    existing_technology: str | None = Field(default=None, max_length=15000)
    keywords: list[str] | None = Field(default=None, max_length=30)
    inventor_info: InventorInfoSchema | None = None
    status: Literal["draft", "submitted"] = "draft"

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("Invention title must be at least 3 characters.")
        return cleaned

    @field_validator("key_features")
    @classmethod
    def clean_key_features(cls, values: list[str] | None) -> list[str] | None:
        return _clean_string_list(values, 500)

    @field_validator("keywords")
    @classmethod
    def clean_keywords(cls, values: list[str] | None) -> list[str] | None:
        return _clean_string_list(values, 80)

    @model_validator(mode="after")
    def validate_submitted_content(self) -> "InventionCreateRequest":
        if self.status == "submitted":
            combined = " ".join(
                part.strip()
                for part in (
                    self.problem_statement or "",
                    self.proposed_solution or "",
                    self.description or "",
                )
                if part and part.strip()
            )
            if len(combined) < 20:
                raise ValueError(
                    "Submitted inventions require at least 20 characters across problem statement, proposed solution, or detailed description."
                )
        return self


class InventionUpdateRequest(BaseModel):
    """Partial update payload for invention details or status transitions."""

    title: str | None = Field(default=None, min_length=3, max_length=250)
    technical_field: str | None = Field(default=None, max_length=120)
    problem_statement: str | None = Field(default=None, max_length=10000)
    proposed_solution: str | None = Field(default=None, max_length=15000)
    description: str | None = Field(default=None, max_length=50000)
    key_features: list[str] | None = Field(default=None, max_length=30)
    advantages: str | None = Field(default=None, max_length=10000)
    existing_technology: str | None = Field(default=None, max_length=15000)
    keywords: list[str] | None = Field(default=None, max_length=30)
    inventor_info: InventorInfoSchema | None = None
    status: InventionStatus | None = None

    @field_validator("title")
    @classmethod
    def clean_optional_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("Invention title must be at least 3 characters.")
        return cleaned

    @field_validator("key_features")
    @classmethod
    def clean_key_features(cls, values: list[str] | None) -> list[str] | None:
        return _clean_string_list(values, 500)

    @field_validator("keywords")
    @classmethod
    def clean_keywords(cls, values: list[str] | None) -> list[str] | None:
        return _clean_string_list(values, 80)


class DocumentResponse(BaseModel):
    """Document metadata and extracted text response (never exposes server paths or storage keys)."""

    model_config = ConfigDict(from_attributes=True)

    document_id: uuid.UUID
    invention_id: uuid.UUID
    file_name: str
    file_type: Literal["pdf", "docx", "txt"]
    mime_type: str
    file_size_bytes: int
    sha256_checksum: str
    extraction_status: ExtractionStatus
    extraction_method: str | None = None
    page_count: int | None = None
    extracted_text: str | None = None
    extraction_error: str | None = None
    uploaded_at: datetime


class DocumentListResponse(BaseModel):
    """List of documents attached to an invention."""

    items: list[DocumentResponse]
    total: int


class InventionResponse(BaseModel):
    """Full invention response with attached documents."""

    model_config = ConfigDict(from_attributes=True)

    invention_id: uuid.UUID
    user_id: uuid.UUID
    title: str
    technical_field: str | None = None
    problem_statement: str | None = None
    proposed_solution: str | None = None
    description: str | None = None
    key_features: list[str] | None = None
    advantages: str | None = None
    existing_technology: str | None = None
    keywords: list[str] | None = None
    inventor_info: InventorInfoSchema | None = None
    status: InventionStatus
    extracted_combined_text: str | None = None
    archived_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    documents: list[DocumentResponse] = Field(default_factory=list)


class InventionSummaryResponse(BaseModel):
    """Lightweight invention summary for list/dashboard views."""

    model_config = ConfigDict(from_attributes=True)

    invention_id: uuid.UUID
    user_id: uuid.UUID
    title: str
    technical_field: str | None = None
    status: InventionStatus
    keywords: list[str] | None = None
    document_count: int = 0
    created_at: datetime
    updated_at: datetime


class InventionListResponse(BaseModel):
    """Paginated list of user inventions."""

    items: list[InventionSummaryResponse]
    total: int
    limit: int
    offset: int
