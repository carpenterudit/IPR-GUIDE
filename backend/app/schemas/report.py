"""Pydantic v2 schemas for M7 PDF report generation, metadata, listing, and deletion."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

GenerationStatus = Literal["pending", "completed", "failed"]

REPORT_LEGAL_DISCLAIMER = (
    "IMPORTANT DISCLAIMER: IPR Guide provides preliminary intellectual property research "
    "and documentation-preparation assistance only. This report does NOT constitute legal "
    "advice, determine patentability or legal novelty, guarantee originality, provide a "
    "freedom-to-operate opinion, determine patent infringement, or file patent applications. "
    "Similarity metrics represent algorithmic / model-generated estimates over retrieved "
    "abstracts and metadata only. Consult a qualified patent attorney or registered patent "
    "agent before making legal or filing decisions."
)


class GenerateReportRequest(BaseModel):
    """Options controlling M7 PDF report generation."""

    force_regenerate: bool = False
    include_appendix_urls: bool = True
    max_sources: int = Field(default=30, ge=1, le=100)
    confidentiality_label: str = Field(
        default="Confidential — Preliminary Research Draft", max_length=120
    )


class ReportSectionAvailability(BaseModel):
    """Indicates which upstream stages had saved project data for this report."""

    invention_details: bool = True
    documents_count: int = 0
    ai_feature_analysis: bool = False
    prior_art_discovery: bool = False
    similarity_comparison: bool = False
    technical_gaps: bool = False
    recommendations: bool = False


class ReportPreviewKeyValue(BaseModel):
    """Sanitized label/value metadata pair for structured report previews."""

    label: str
    value: str


class ReportPreviewTable(BaseModel):
    """Sanitized structured table rendered inside a report preview section."""

    columns: list[str] = Field(default_factory=list)
    rows: list[list[str]] = Field(default_factory=list)


class ReportPreviewSection(BaseModel):
    """Single sanitized section in canonical order (A-K) without untrusted HTML."""

    key: str
    code: str
    title: str
    available: bool = True
    summary: str | None = None
    paragraphs: list[str] = Field(default_factory=list)
    key_values: list[ReportPreviewKeyValue] = Field(default_factory=list)
    bullets: list[str] = Field(default_factory=list)
    table: ReportPreviewTable | None = None
    empty_reason: str | None = None


PreviewMode = Literal["full_snapshot", "legacy_summary", "metadata_only"]


class ReportMetadataResponse(BaseModel):
    """Public metadata (and optional structured preview) for a PDF report without disk paths."""

    model_config = ConfigDict(from_attributes=True)

    report_id: uuid.UUID
    invention_id: uuid.UUID
    invention_title: str | None = None
    invention_status: str | None = None
    analysis_id: uuid.UUID | None = None
    search_run_id: uuid.UUID | None = None
    report_title: str
    file_name: str
    file_size_bytes: int
    mime_type: str = "application/pdf"
    generation_status: GenerationStatus
    report_version: int
    page_count: int | None = None
    sha256_checksum: str | None = None
    duplicate_reused: bool = False
    sections_available: ReportSectionAvailability | None = None
    report_options: dict[str, Any] | None = None
    error_message: str | None = None
    legal_disclaimer: str = REPORT_LEGAL_DISCLAIMER
    preview_available: bool = False
    preview_mode: PreviewMode | None = None
    preview_sections: list[ReportPreviewSection] = Field(default_factory=list)
    generated_at: datetime


class ReportListResponse(BaseModel):
    """List of PDF reports generated for an invention."""

    invention_id: uuid.UUID
    total: int
    items: list[ReportMetadataResponse] = Field(default_factory=list)


class GlobalReportListResponse(BaseModel):
    """Paginated My Reports response across user's inventions."""

    total: int
    limit: int
    offset: int
    items: list[ReportMetadataResponse] = Field(default_factory=list)


class ReportDeleteResponse(BaseModel):
    """Confirmation of deleting a report record and its private stored PDF."""

    report_id: uuid.UUID
    deleted: bool = True
    message: str = "Report deleted permanently."
