"""Pydantic v2 schemas for M4 AI/NLP feature extraction and analysis endpoints."""

from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

ExtractionMethod = Literal["ai", "deterministic"]
FeatureCategory = Literal[
    "core_feature",
    "supporting_feature",
    "component",
    "working_mechanism",
    "advantage",
]
AnalysisStatus = Literal["pending", "processing", "completed", "failed"]

_HTML_TAG_RE = re.compile(r"<[^>]+>")


def _sanitize_text(value: str) -> str:
    cleaned = _HTML_TAG_RE.sub("", value)
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", cleaned)
    return cleaned.strip()


class ExtractedFeatureItem(BaseModel):
    """Single structured technical feature validated from AI or deterministic output."""

    feature_name: str = Field(..., min_length=2, max_length=200)
    description: str = Field(..., min_length=5, max_length=2000)
    feature_category: FeatureCategory = "core_feature"
    evidence_text: str | None = Field(default=None, max_length=1000)
    source_reference: str | None = Field(default=None, max_length=255)
    confidence_score: float = Field(default=0.75, ge=0.0, le=1.0)
    extraction_method: ExtractionMethod = "ai"
    importance: Literal["high", "medium", "low"] = "medium"

    @field_validator("feature_name", "description")
    @classmethod
    def clean_required(cls, value: str) -> str:
        return _sanitize_text(value)

    @field_validator("evidence_text", "source_reference")
    @classmethod
    def clean_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = _sanitize_text(value)
        return cleaned or None


class ComponentFunctionItem(BaseModel):
    """Component and its technical function inside the invention."""

    component_name: str = Field(..., min_length=1, max_length=160)
    function: str = Field(..., min_length=2, max_length=1000)
    source_reference: str | None = Field(default=None, max_length=255)

    @field_validator("component_name", "function")
    @classmethod
    def clean_text(cls, value: str) -> str:
        return _sanitize_text(value)


class ComponentRelationshipItem(BaseModel):
    """Technical interaction/relationship between two components."""

    source_component: str = Field(..., min_length=1, max_length=160)
    target_component: str = Field(..., min_length=1, max_length=160)
    relationship: str = Field(..., min_length=2, max_length=600)

    @field_validator("source_component", "target_component", "relationship")
    @classmethod
    def clean_text(cls, value: str) -> str:
        return _sanitize_text(value)


class StructuredExtractionPayload(BaseModel):
    """Complete structured invention extraction validated by Pydantic v2."""

    invention_title: str = Field(..., min_length=1, max_length=250)
    technical_field: str = Field(default="General Technology", max_length=120)
    summary: str = Field(..., min_length=10, max_length=3000)
    technical_problem: str = Field(default="Not explicitly stated in submission.", max_length=4000)
    proposed_solution: str = Field(default="Not explicitly stated in submission.", max_length=5000)
    core_technical_features: list[ExtractedFeatureItem] = Field(default_factory=list)
    supporting_features: list[ExtractedFeatureItem] = Field(default_factory=list)
    components_and_functions: list[ComponentFunctionItem] = Field(default_factory=list)
    working_mechanism: str = Field(default="Not explicitly detailed in submission.", max_length=5000)
    technical_advantages: list[str] = Field(default_factory=list)
    technical_keywords: list[str] = Field(default_factory=list)
    possible_applications: list[str] = Field(default_factory=list)
    component_relationships: list[ComponentRelationshipItem] = Field(default_factory=list)
    missing_or_unclear_info: list[str] = Field(default_factory=list)

    @field_validator(
        "invention_title",
        "technical_field",
        "summary",
        "technical_problem",
        "proposed_solution",
        "working_mechanism",
    )
    @classmethod
    def sanitize_strings(cls, value: str) -> str:
        return _sanitize_text(value)

    @field_validator(
        "technical_advantages",
        "technical_keywords",
        "possible_applications",
        "missing_or_unclear_info",
    )
    @classmethod
    def sanitize_string_lists(cls, values: list[str]) -> list[str]:
        cleaned: list[str] = []
        seen: set[str] = set()
        for raw in values:
            item = _sanitize_text(raw)
            if item and item.lower() not in seen:
                seen.add(item.lower())
                cleaned.append(item[:400])
        return cleaned


class AnalyzeInventionRequest(BaseModel):
    """Request body for triggering invention feature extraction."""

    force_rerun: bool = False


class ExtractedFeatureResponse(BaseModel):
    """API response schema for persisted ExtractedFeature rows."""

    model_config = ConfigDict(from_attributes=True)

    feature_id: uuid.UUID
    analysis_id: uuid.UUID
    feature_code: str
    feature_name: str
    description: str
    feature_category: str
    evidence_text: str | None = None
    source_reference: str | None = None
    confidence_score: float
    extraction_method: ExtractionMethod
    importance: str
    created_at: datetime


class ExtractedFeatureListResponse(BaseModel):
    """List of features for a given analysis."""

    analysis_id: uuid.UUID
    items: list[ExtractedFeatureResponse]
    total: int


class AnalysisResponse(BaseModel):
    """Full analysis response including structured extraction, features, and disclaimer."""

    model_config = ConfigDict(from_attributes=True)

    analysis_id: uuid.UUID
    invention_id: uuid.UUID
    status: str
    current_stage: str
    progress_percent: int
    extraction_method: str | None = None
    is_fallback: bool = False
    llm_provider_used: str | None = None
    ai_summary: str | None = None
    structured_extraction: StructuredExtractionPayload | None = None
    search_keywords: list[str] | None = None
    completeness_score: int | None = None
    warnings: list[str] = Field(default_factory=list)
    error_message: str | None = None
    duplicate_reused: bool = False
    legal_disclaimer: str
    extracted_features: list[ExtractedFeatureResponse] = Field(default_factory=list)
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime


class AnalysisSummaryResponse(BaseModel):
    """Lightweight summary row when listing analyses for an invention."""

    analysis_id: uuid.UUID
    invention_id: uuid.UUID
    status: str
    current_stage: str
    progress_percent: int
    extraction_method: str | None = None
    is_fallback: bool = False
    llm_provider_used: str | None = None
    completeness_score: int | None = None
    feature_count: int = 0
    warnings: list[str] = Field(default_factory=list)
    error_message: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime


class AnalysisListResponse(BaseModel):
    """List of analysis runs for an invention."""

    invention_id: uuid.UUID
    items: list[AnalysisSummaryResponse]
    total: int


# ---------------------------------------------------------------------------
# M9.1 Unified Asynchronous Analysis Pipeline Schemas
# ---------------------------------------------------------------------------

PipelineStageLiteral = Literal[
    "queued",
    "validating_documents",
    "extracting_features",
    "discovering_prior_art",
    "comparing_results",
    "generating_report",
    "completed",
]
PipelineStatusLiteral = Literal[
    "queued",
    "processing",
    "completed",
    "completed_with_warnings",
    "failed",
]


class PipelineStartRequest(BaseModel):
    """Request body to launch a unified asynchronous end-to-end research pipeline."""

    invention_id: uuid.UUID
    generate_report: bool = True
    force_rerun: bool = False
    include_appendix_urls: bool = True


class PipelineStartResponse(BaseModel):
    """Initial response returned immediately upon queuing an async analysis pipeline."""

    model_config = ConfigDict(from_attributes=True)

    analysis_id: uuid.UUID
    invention_id: uuid.UUID
    execution_mode: str = "pipeline"
    status: str
    current_stage: str
    progress_percent: int
    generate_report: bool
    completed_stages: list[str] = Field(default_factory=list)
    execution_note: str
    legal_disclaimer: str
    started_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class PipelineStatusResponse(BaseModel):
    """Detailed live stage progress and outcome of an analysis execution."""

    model_config = ConfigDict(from_attributes=True)

    analysis_id: uuid.UUID
    invention_id: uuid.UUID
    execution_mode: str = "pipeline"
    status: str
    current_stage: str
    progress_percent: int
    generate_report: bool = False
    completed_stages: list[str] = Field(default_factory=list)
    stage_results: dict[str, Any] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    error_message: str | None = None
    legal_disclaimer: str
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class PipelineHistoryItem(BaseModel):
    """Summary entry for authenticated user's analysis history list."""

    analysis_id: uuid.UUID
    invention_id: uuid.UUID
    invention_title: str
    invention_status: str
    execution_mode: str
    status: str
    current_stage: str
    progress_percent: int
    generate_report: bool = False
    completed_stages: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    error_message: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class PipelineHistoryListResponse(BaseModel):
    """Paginated analysis history for current user (or admin view)."""

    items: list[PipelineHistoryItem]
    total: int
    limit: int
    offset: int


class PipelineRetryResponse(BaseModel):
    """Response returned when retrying or resuming a failed pipeline execution."""

    analysis_id: uuid.UUID
    invention_id: uuid.UUID
    retry_mode: Literal["resumed", "restarted"]
    resumed_from_stage: str
    reused_stages: list[str] = Field(default_factory=list)
    previous_attempts_count: int
    status: str
    current_stage: str
    progress_percent: int
    completed_stages: list[str] = Field(default_factory=list)
    updated_at: datetime
