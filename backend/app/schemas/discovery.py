"""Pydantic v2 schemas for M5 Prior Art Discovery, Queries, Sources, and Search Runs."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

ProviderKey = Literal[
    "openalex",
    "crossref",
    "arxiv",
    "demo_patent_corpus",
    "patentsview",
]


class GeneratedQueriesPayload(BaseModel):
    """Structured search queries derived from invention + extracted features (never verified source records)."""

    query_notice: str = (
        "Generated Search Queries — derived from submitted invention text and extracted features, not verified external records."
    )
    primary_query: str
    exact_phrase_queries: list[str] = Field(default_factory=list)
    keyword_combination_queries: list[str] = Field(default_factory=list)
    synonym_expanded_queries: list[str] = Field(default_factory=list)
    technical_concept_queries: list[str] = Field(default_factory=list)


class DiscoverPriorArtRequest(BaseModel):
    """Request parameters for triggering prior-art discovery on an invention."""

    providers: list[ProviderKey] | None = None
    max_results_per_provider: int | None = Field(default=None, ge=1, le=25)


class MatchedFeatureRef(BaseModel):
    """Feature-to-source match reference produced by explainable relevance ranking."""

    feature_code: str
    feature_name: str
    overlap_terms: list[str] = Field(default_factory=list)


class ProviderRunResponse(BaseModel):
    """Per-provider execution outcome inside a discovery run."""

    model_config = ConfigDict(from_attributes=True)

    run_id: uuid.UUID
    provider_key: str
    query_used: str | None = None
    status: str
    results_count: int
    error_detail: str | None = None
    duration_ms: int | None = None


class SourceDocumentResponse(BaseModel):
    """Normalized source document metadata (never invents missing fields)."""

    model_config = ConfigDict(from_attributes=True)

    source_id: uuid.UUID
    source_provider: str
    source_type: str
    external_id: str | None = None
    doi: str | None = None
    publication_number: str | None = None
    title: str
    abstract: str | None = None
    authors: list[str] = Field(default_factory=list)
    publication_date: str | None = None
    original_url: str | None = None
    is_demo_data: bool = False
    retrieved_at: datetime


class RankedSourceMatchResponse(BaseModel):
    """Source document paired with explainable preliminary relevance ranking."""

    match_id: uuid.UUID
    rank_order: int
    relevance_score: float
    relevance_percent: int
    relevance_band: Literal["High", "Moderate", "Low"]
    score_label: str = (
        "Algorithmic Relevance Estimate — Not a Legal Novelty or Patentability Score"
    )
    score_explanation: str
    matched_features: list[MatchedFeatureRef] = Field(default_factory=list)
    matched_keywords: list[str] = Field(default_factory=list)
    source: SourceDocumentResponse


class SearchRunResponse(BaseModel):
    """Full prior-art discovery run details including queries, provider statuses, and ranked results."""

    search_run_id: uuid.UUID
    invention_id: uuid.UUID
    analysis_id: uuid.UUID | None = None
    status: str
    generated_queries: GeneratedQueriesPayload
    total_sources_found: int
    warnings: list[str] = Field(default_factory=list)
    error_message: str | None = None
    legal_disclaimer: str
    provider_runs: list[ProviderRunResponse] = Field(default_factory=list)
    results: list[RankedSourceMatchResponse] = Field(default_factory=list)
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime


class SearchRunSummaryResponse(BaseModel):
    """Lightweight discovery run item for history list."""

    search_run_id: uuid.UUID
    invention_id: uuid.UUID
    analysis_id: uuid.UUID | None = None
    status: str
    total_sources_found: int
    warnings: list[str] = Field(default_factory=list)
    provider_runs: list[ProviderRunResponse] = Field(default_factory=list)
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime


class SearchRunListResponse(BaseModel):
    """List of prior-art discovery runs for an invention."""

    invention_id: uuid.UUID
    items: list[SearchRunSummaryResponse]
    total: int


class InventionSourcesListResponse(BaseModel):
    """Ranked prior-art sources retrieved for an invention."""

    invention_id: uuid.UUID
    search_run_id: uuid.UUID | None = None
    legal_disclaimer: str
    items: list[RankedSourceMatchResponse]
    total: int


class SourceDetailResponse(BaseModel):
    """Single retrieved source detail with matched features across user's invention runs."""

    source: SourceDocumentResponse
    legal_disclaimer: str
    matches: list[dict[str, Any]] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# M9.2.1 Standalone Patent & Research Search Schemas
# ---------------------------------------------------------------------------

StandaloneProviderStatusValue = Literal[
    "success",
    "empty",
    "failed",
    "rate_limited",
    "disabled",
    "timeout",
]


class StandaloneProviderStatus(BaseModel):
    """Per-provider execution status for standalone search without secrets or traces."""

    provider_key: str
    display_name: str
    status: StandaloneProviderStatusValue
    results_count: int = 0
    error_detail: str | None = None
    duration_ms: int = 0


class StandaloneSearchResultItem(BaseModel):
    """Normalized standalone search result item with preliminary algorithmic relevance estimate."""

    rank_order: int
    title: str
    abstract: str | None = None
    authors: list[str] = Field(default_factory=list)
    publication_date: str | None = None
    doi: str | None = None
    publication_number: str | None = None
    external_id: str | None = None
    source: str
    source_url: str | None = None
    document_type: str
    is_demo_data: bool = False
    relevance_score: float
    relevance_percent: int
    relevance_band: Literal["High", "Moderate", "Low"]
    score_label: str = (
        "Preliminary Algorithmic Estimate — Not a Legal Novelty or Patentability Score"
    )
    score_explanation: str
    matched_keywords: list[str] = Field(default_factory=list)
    metadata_limitations: list[str] = Field(default_factory=list)
    retrieved_at: datetime


class StandaloneSearchResponse(BaseModel):
    """Paginated standalone keyword search response across prior-art and research providers."""

    query: str
    providers_requested: list[str]
    total: int
    page: int
    limit: int
    total_pages: int
    has_more: bool
    provider_statuses: list[StandaloneProviderStatus] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    legal_disclaimer: str
    results: list[StandaloneSearchResultItem] = Field(default_factory=list)
