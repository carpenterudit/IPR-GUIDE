"""Analysis run, extracted features, retrieved sources, comparisons, gaps, recommendations, and reports."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.invention import Invention
    from app.models.system import AnalysisSourceRun
    from app.models.user import User


class Analysis(Base):
    """Tracks an end-to-end preliminary IPR analysis run."""

    __tablename__ = "analyses"
    __table_args__ = (
        CheckConstraint(
            "progress_percent BETWEEN 0 AND 100", name="ck_analyses_progress_percent"
        ),
        CheckConstraint(
            "completeness_score IS NULL OR completeness_score BETWEEN 0 AND 100",
            name="ck_analyses_completeness_score",
        ),
        CheckConstraint(
            "execution_mode IN ('standalone', 'pipeline')",
            name="ck_analyses_execution_mode",
        ),
        Index("ix_analyses_invention_created", "invention_id", text("created_at DESC")),
        Index("ix_analyses_execution_status", "invention_id", "execution_mode", "status"),
    )

    analysis_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    invention_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventions.invention_id", ondelete="CASCADE"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="pending", server_default=text("'pending'")
    )
    current_stage: Mapped[str] = mapped_column(
        String(40), nullable=False, default="pending", server_default=text("'pending'")
    )
    progress_percent: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    execution_mode: Mapped[str] = mapped_column(
        String(20), nullable=False, default="standalone", server_default=text("'standalone'")
    )
    generate_report: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    completed_stages: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)
    stage_results: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    input_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    extraction_method: Mapped[str | None] = mapped_column(String(30), nullable=True)
    is_fallback: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    ai_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    structured_extraction: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB, nullable=True
    )
    search_keywords: Mapped[list[str] | dict[str, Any] | None] = mapped_column(
        JSONB, nullable=True
    )
    completeness_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    llm_provider_used: Mapped[str | None] = mapped_column(String(60), nullable=True)
    warnings: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    invention: Mapped["Invention"] = relationship(back_populates="analyses")
    extracted_features: Mapped[list["ExtractedFeature"]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan"
    )
    source_runs: Mapped[list["AnalysisSourceRun"]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan"
    )
    comparisons: Mapped[list["Comparison"]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan"
    )
    documentation_gaps: Mapped[list["DocumentationGap"]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan"
    )
    recommendations: Mapped[list["Recommendation"]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan"
    )
    reports: Mapped[list["Report"]] = relationship(
        back_populates="analysis"
    )


class ExtractedFeature(Base):
    """Atomic technical feature extracted from an invention submission."""

    __tablename__ = "extracted_features"
    __table_args__ = (
        CheckConstraint(
            "confidence_score >= 0.0 AND confidence_score <= 1.0",
            name="ck_extracted_features_confidence",
        ),
        CheckConstraint(
            "extraction_method IN ('ai', 'deterministic')",
            name="ck_extracted_features_method",
        ),
        Index("ix_extracted_features_analysis_id", "analysis_id"),
    )

    feature_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    analysis_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("analyses.analysis_id", ondelete="CASCADE"),
        nullable=False,
    )
    feature_code: Mapped[str] = mapped_column(String(16), nullable=False)
    feature_name: Mapped[str] = mapped_column(String(200), nullable=False)
    feature_text: Mapped[str] = mapped_column(Text, nullable=False)
    feature_type: Mapped[str] = mapped_column(String(40), nullable=False)
    evidence_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_reference: Mapped[str | None] = mapped_column(String(255), nullable=True)
    confidence_score: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.75, server_default=text("0.75")
    )
    extraction_method: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="deterministic",
        server_default=text("'deterministic'"),
    )
    importance: Mapped[str] = mapped_column(
        String(20), nullable=False, default="medium", server_default=text("'medium'")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    analysis: Mapped["Analysis"] = relationship(back_populates="extracted_features")


class SourceDocument(Base):
    """Normalized metadata of retrieved patent or academic research publications."""

    __tablename__ = "source_documents"
    __table_args__ = (
        Index(
            "uq_source_documents_provider_ext_id",
            "source_provider",
            "external_id",
            unique=True,
            postgresql_where=text("external_id IS NOT NULL"),
        ),
        Index("ix_source_docs_pub_num", "publication_number"),
    )

    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    source_provider: Mapped[str] = mapped_column(String(40), nullable=False)
    source_type: Mapped[str] = mapped_column(String(30), nullable=False)
    external_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    doi: Mapped[str | None] = mapped_column(String(160), nullable=True, index=True)
    publication_number: Mapped[str | None] = mapped_column(String(120), nullable=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    abstract: Mapped[str | None] = mapped_column(Text, nullable=True)
    authors_or_assignees: Mapped[list[str] | None] = mapped_column(
        JSONB, nullable=True
    )
    publication_date: Mapped[str | None] = mapped_column(String(30), nullable=True)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_demo_data: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    raw_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    retrieved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    comparisons: Mapped[list["Comparison"]] = relationship(
        back_populates="source_document", cascade="all, delete-orphan"
    )


class Comparison(Base):
    """Feature-level comparison and model-estimated similarity between an invention and source."""

    __tablename__ = "comparisons"
    __table_args__ = (
        CheckConstraint(
            "semantic_score BETWEEN 0.0 AND 1.0", name="ck_comparisons_semantic_score"
        ),
        CheckConstraint(
            "model_estimate_percent BETWEEN 0 AND 100",
            name="ck_comparisons_model_estimate",
        ),
        CheckConstraint(
            "similarity_band IN ('High', 'Moderate', 'Low')",
            name="ck_comparisons_similarity_band",
        ),
        CheckConstraint(
            "confidence_indicator IN ('high', 'medium', 'low')",
            name="ck_comparisons_confidence_indicator",
        ),
        Index("ix_comparisons_analysis_rank", "analysis_id", "rank_order"),
        Index(
            "ix_comparisons_invention_created",
            "invention_id",
            text("created_at DESC"),
        ),
        Index("ix_comparisons_input_signature", "input_signature"),
    )

    comparison_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    invention_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventions.invention_id", ondelete="CASCADE"),
        nullable=False,
    )
    analysis_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("analyses.analysis_id", ondelete="CASCADE"),
        nullable=True,
    )
    search_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("invention_search_runs.search_run_id", ondelete="SET NULL"),
        nullable=True,
    )
    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("source_documents.source_id", ondelete="CASCADE"),
        nullable=False,
    )
    rank_order: Mapped[int] = mapped_column(Integer, nullable=False)
    semantic_score: Mapped[float] = mapped_column(Float, nullable=False)
    model_estimate_percent: Mapped[int] = mapped_column(Integer, nullable=False)
    similarity_band: Mapped[str] = mapped_column(String(20), nullable=False)
    comparison_method: Mapped[str] = mapped_column(
        String(60),
        nullable=False,
        default="tfidf_cosine",
        server_default=text("'tfidf_cosine'"),
    )
    provider_used: Mapped[str | None] = mapped_column(String(80), nullable=True)
    confidence_indicator: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="medium",
        server_default=text("'medium'"),
    )
    feature_similarity_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    problem_solution_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    keyword_concept_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    input_signature: Mapped[str | None] = mapped_column(String(64), nullable=True)
    findings: Mapped[str] = mapped_column(Text, nullable=False)
    matched_features: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONB, nullable=True
    )
    differences: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)
    overlapping_concepts: Mapped[list[str] | None] = mapped_column(
        JSONB, nullable=True
    )
    further_investigation: Mapped[list[str] | None] = mapped_column(
        JSONB, nullable=True
    )
    evidence_excerpts: Mapped[list[str] | dict[str, Any] | None] = mapped_column(
        JSONB, nullable=True
    )
    evidence_references: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONB, nullable=True
    )
    is_ai_generated: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    invention: Mapped["Invention"] = relationship(back_populates="comparisons")
    analysis: Mapped["Analysis | None"] = relationship(back_populates="comparisons")
    source_document: Mapped["SourceDocument"] = relationship(back_populates="comparisons")


class DocumentationGap(Base):
    """Identified missing or unclear technical details in an invention submission."""

    __tablename__ = "documentation_gaps"
    __table_args__ = (
        CheckConstraint(
            "severity IN ('high', 'medium', 'low')", name="ck_gaps_severity"
        ),
        CheckConstraint(
            "detection_method IN ('ai', 'deterministic')",
            name="ck_gaps_detection_method",
        ),
        Index("ix_gaps_analysis_id", "analysis_id"),
        Index("ix_gaps_invention_id", "invention_id"),
    )

    gap_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    invention_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventions.invention_id", ondelete="CASCADE"),
        nullable=False,
    )
    analysis_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("analyses.analysis_id", ondelete="CASCADE"),
        nullable=True,
    )
    category: Mapped[str] = mapped_column(String(60), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False)
    related_feature: Mapped[str | None] = mapped_column(String(200), nullable=True)
    evidence_or_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    suggested_clarification_question: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )
    detection_method: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="deterministic",
        server_default=text("'deterministic'"),
    )
    provider_used: Mapped[str | None] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    invention: Mapped["Invention"] = relationship(back_populates="documentation_gaps")
    analysis: Mapped["Analysis | None"] = relationship(back_populates="documentation_gaps")
    recommendations: Mapped[list["Recommendation"]] = relationship(
        back_populates="gap"
    )


class Recommendation(Base):
    """Actionable documentation improvement suggestions grounded in analysis findings."""

    __tablename__ = "recommendations"
    __table_args__ = (
        CheckConstraint(
            "priority IN ('high', 'medium', 'low')", name="ck_recommendations_priority"
        ),
        CheckConstraint(
            "detection_method IN ('ai', 'deterministic')",
            name="ck_recommendations_detection_method",
        ),
        Index("ix_recommendations_analysis_id", "analysis_id"),
        Index("ix_recommendations_invention_id", "invention_id"),
    )

    recommendation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    invention_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventions.invention_id", ondelete="CASCADE"),
        nullable=False,
    )
    analysis_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("analyses.analysis_id", ondelete="CASCADE"),
        nullable=True,
    )
    gap_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("documentation_gaps.gap_id", ondelete="SET NULL"),
        nullable=True,
    )
    recommendation_type: Mapped[str] = mapped_column(
        String(60),
        nullable=False,
        default="documentation_clarification",
        server_default=text("'documentation_clarification'"),
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[str] = mapped_column(
        String(20), nullable=False, default="medium", server_default=text("'medium'")
    )
    related_feature: Mapped[str | None] = mapped_column(String(200), nullable=True)
    grounded_in_sources: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)
    detection_method: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="deterministic",
        server_default=text("'deterministic'"),
    )
    is_ai_generated: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    provider_used: Mapped[str | None] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    invention: Mapped["Invention"] = relationship(back_populates="recommendations")
    analysis: Mapped["Analysis | None"] = relationship(back_populates="recommendations")
    gap: Mapped["DocumentationGap | None"] = relationship(
        back_populates="recommendations"
    )


class Report(Base):
    """Generated PDF report metadata, storage key, and structured JSON preview snapshot."""

    __tablename__ = "reports"
    __table_args__ = (
        CheckConstraint(
            "generation_status IN ('pending', 'completed', 'failed')",
            name="ck_reports_generation_status",
        ),
        Index("ix_reports_invention_generated", "invention_id", text("generated_at DESC")),
        Index("ix_reports_user_id", "user_id"),
        Index("ix_reports_input_signature", "input_signature"),
    )

    report_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.user_id", ondelete="CASCADE"),
        nullable=False,
    )
    invention_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventions.invention_id", ondelete="CASCADE"),
        nullable=False,
    )
    analysis_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("analyses.analysis_id", ondelete="SET NULL"),
        nullable=True,
    )
    search_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("invention_search_runs.search_run_id", ondelete="SET NULL"),
        nullable=True,
    )
    report_title: Mapped[str] = mapped_column(
        String(300),
        nullable=False,
        default="IPR Preliminary Research Report",
        server_default=text("'IPR Preliminary Research Report'"),
    )
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_key: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    mime_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        default="application/pdf",
        server_default=text("'application/pdf'"),
    )
    generation_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="completed",
        server_default=text("'completed'"),
    )
    report_version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=text("1")
    )
    report_options: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    input_signature: Mapped[str | None] = mapped_column(String(64), nullable=True)
    sha256_checksum: Mapped[str | None] = mapped_column(String(64), nullable=True)
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    report_snapshot: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB, nullable=True
    )
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    user: Mapped["User"] = relationship()
    invention: Mapped["Invention"] = relationship(back_populates="reports")
    analysis: Mapped["Analysis | None"] = relationship(back_populates="reports")
