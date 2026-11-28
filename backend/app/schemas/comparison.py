"""Pydantic v2 schemas for M6 semantic similarity, comparisons, gaps, and recommendations."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SimilarityBand = Literal["High", "Moderate", "Low"]
ConfidenceLevel = Literal["high", "medium", "low"]
SeverityLevel = Literal["high", "medium", "low"]
DetectionMethod = Literal["ai", "deterministic"]
FeatureOverlapStatus = Literal[
    "similar",
    "partially_overlapping",
    "different",
    "insufficient_source_detail",
]

SIMILARITY_SCORE_DISCLAIMER = (
    "Model / Algorithmic Similarity Estimate — reflects text, feature, and semantic overlap "
    "with retrieved abstracts/titles only. It is NOT a legal novelty, patentability, "
    "infringement, or freedom-to-operate determination."
)

GAP_LEGAL_DISCLAIMER = (
    "Documentation gaps identify missing, unclear, or underspecified technical details for "
    "preliminary research readiness. Missing details or prior-art overlap do NOT establish "
    "whether an invention is legally novel or patentable."
)


class CompareInventionRequest(BaseModel):
    """Parameters for triggering semantic comparison and technical gap detection."""

    force_rerun: bool = False
    use_embeddings: bool = True
    use_gemini: bool = False
    source_ids: list[uuid.UUID] | None = None
    max_sources: int = Field(default=10, ge=1, le=25)


class FeatureComparisonItem(BaseModel):
    """Feature-level similarity and evidence breakdown against a prior-art source."""

    feature_code: str
    feature_name: str
    similarity_score: float = Field(..., ge=0.0, le=1.0)
    overlap_status: FeatureOverlapStatus
    explanation: str
    matched_terms: list[str] = Field(default_factory=list)
    source_evidence: str | None = None
    evidence_reference: str | None = None


class EvidenceReferenceItem(BaseModel):
    """Verified excerpt and citation pointing to an actual source document or invention text."""

    reference_type: Literal["source_document", "invention_submission"]
    title: str
    provider: str | None = None
    publication_number_or_doi: str | None = None
    url: str | None = None
    excerpt: str
    verified: bool = True


class ComparisonSourceSummary(BaseModel):
    """Verified source document metadata displayed beside AI comparison observations."""

    source_id: uuid.UUID
    source_provider: str
    source_type: str
    doi: str | None = None
    publication_number: str | None = None
    title: str
    abstract: str | None = None
    authors: list[str] = Field(default_factory=list)
    publication_date: str | None = None
    original_url: str | None = None
    is_demo_data: bool = False


class InventionComparisonContext(BaseModel):
    """Invention summary fields shown side-by-side with prior-art source details."""

    invention_id: uuid.UUID
    title: str
    technical_field: str | None = None
    problem_statement: str | None = None
    proposed_solution: str | None = None
    feature_count: int = 0


class ComparisonItemResponse(BaseModel):
    """Persisted comparison record between an invention and one prior-art source."""

    model_config = ConfigDict(from_attributes=True)

    comparison_id: uuid.UUID
    invention_id: uuid.UUID
    analysis_id: uuid.UUID | None = None
    search_run_id: uuid.UUID | None = None
    source_id: uuid.UUID
    rank_order: int
    overall_similarity_score: float = Field(..., ge=0.0, le=1.0)
    model_estimate_percent: int = Field(..., ge=0, le=100)
    similarity_band: SimilarityBand
    score_label: str = SIMILARITY_SCORE_DISCLAIMER
    comparison_method: str
    provider_used: str | None = None
    confidence_indicator: ConfidenceLevel
    feature_similarity_score: float | None = None
    problem_solution_score: float | None = None
    keyword_concept_score: float | None = None
    findings: str
    feature_comparisons: list[FeatureComparisonItem] = Field(default_factory=list)
    differing_features: list[str] = Field(default_factory=list)
    overlapping_concepts: list[str] = Field(default_factory=list)
    further_investigation: list[str] = Field(default_factory=list)
    evidence_excerpts: list[str] = Field(default_factory=list)
    evidence_references: list[EvidenceReferenceItem] = Field(default_factory=list)
    is_ai_generated: bool = True
    source: ComparisonSourceSummary
    created_at: datetime


class ComparisonDetailResponse(ComparisonItemResponse):
    """Full comparison record plus side-by-side invention context and legal disclaimers."""

    invention_context: InventionComparisonContext
    legal_disclaimer: str = SIMILARITY_SCORE_DISCLAIMER


class ComparisonListResponse(BaseModel):
    """Persisted comparison history for an invention."""

    invention_id: uuid.UUID
    total: int
    latest_comparison_method: str | None = None
    latest_provider_used: str | None = None
    score_disclaimer: str = SIMILARITY_SCORE_DISCLAIMER
    items: list[ComparisonItemResponse] = Field(default_factory=list)


class DocumentationGapResponse(BaseModel):
    """Persisted technical documentation gap item."""

    model_config = ConfigDict(from_attributes=True)

    gap_id: uuid.UUID
    invention_id: uuid.UUID
    analysis_id: uuid.UUID | None = None
    category: str
    gap_title: str
    description: str
    severity: SeverityLevel
    related_feature: str | None = None
    evidence_or_reason: str | None = None
    suggested_clarification_question: str | None = None
    detection_method: DetectionMethod
    provider_used: str | None = None
    created_at: datetime


class GapListResponse(BaseModel):
    """Technical gap list with severity summary and non-legal disclaimer."""

    invention_id: uuid.UUID
    total: int
    high_count: int = 0
    medium_count: int = 0
    low_count: int = 0
    legal_disclaimer: str = GAP_LEGAL_DISCLAIMER
    items: list[DocumentationGapResponse] = Field(default_factory=list)


class RecommendationResponse(BaseModel):
    """Persisted practical documentation/research recommendation."""

    model_config = ConfigDict(from_attributes=True)

    recommendation_id: uuid.UUID
    invention_id: uuid.UUID
    analysis_id: uuid.UUID | None = None
    gap_id: uuid.UUID | None = None
    recommendation_type: str
    title: str
    description: str
    priority: SeverityLevel
    related_feature: str | None = None
    grounded_in_sources: list[str] = Field(default_factory=list)
    detection_method: DetectionMethod
    is_ai_generated: bool = False
    provider_used: str | None = None
    created_at: datetime


class RecommendationListResponse(BaseModel):
    """Recommendations list with AI/deterministic provenance and non-legal disclaimer."""

    invention_id: uuid.UUID
    total: int
    legal_disclaimer: str = GAP_LEGAL_DISCLAIMER
    items: list[RecommendationResponse] = Field(default_factory=list)


class CompareRunResponse(BaseModel):
    """Complete M6 comparison, gap detection, and recommendation execution response."""

    invention_id: uuid.UUID
    analysis_id: uuid.UUID | None = None
    search_run_id: uuid.UUID | None = None
    duplicate_reused: bool = False
    comparison_method: str
    provider_used: str | None = None
    is_fallback: bool = False
    warnings: list[str] = Field(default_factory=list)
    score_disclaimer: str = SIMILARITY_SCORE_DISCLAIMER
    legal_disclaimer: str = GAP_LEGAL_DISCLAIMER
    comparisons: list[ComparisonItemResponse] = Field(default_factory=list)
    gaps: list[DocumentationGapResponse] = Field(default_factory=list)
    recommendations: list[RecommendationResponse] = Field(default_factory=list)
