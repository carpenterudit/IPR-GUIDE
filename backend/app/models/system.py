"""Data source configuration, per-source analysis run tracking, and system audit logs."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.analysis import Analysis, SourceDocument
    from app.models.invention import Invention
    from app.models.user import User


class DataSource(Base):
    """Admin-configurable external patent and research data source settings."""

    __tablename__ = "data_sources"

    source_config_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    provider_key: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(100), nullable=False)
    source_type: Mapped[str] = mapped_column(String(30), nullable=False)
    is_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    requires_api_key: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    max_results: Mapped[int] = mapped_column(
        Integer, nullable=False, default=10, server_default=text("10")
    )
    timeout_seconds: Mapped[int] = mapped_column(
        Integer, nullable=False, default=12, server_default=text("12")
    )
    base_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    last_health_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    last_health_checked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_health_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    source_runs: Mapped[list["AnalysisSourceRun"]] = relationship(
        back_populates="data_source"
    )


class AnalysisSourceRun(Base):
    """Per-provider search execution status and result count within an analysis or discovery run."""

    __tablename__ = "analysis_source_runs"
    __table_args__ = (
        Index("ix_source_runs_analysis_id", "analysis_id"),
        Index("ix_source_runs_search_run_id", "search_run_id"),
    )

    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    analysis_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("analyses.analysis_id", ondelete="CASCADE"),
        nullable=True,
    )
    search_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("invention_search_runs.search_run_id", ondelete="CASCADE"),
        nullable=True,
    )
    source_config_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("data_sources.source_config_id", ondelete="SET NULL"),
        nullable=True,
    )
    provider_key: Mapped[str] = mapped_column(String(40), nullable=False)
    query_used: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    results_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    error_detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)

    analysis: Mapped["Analysis | None"] = relationship(back_populates="source_runs")
    search_run: Mapped["InventionSearchRun | None"] = relationship(
        back_populates="provider_runs"
    )
    data_source: Mapped["DataSource | None"] = relationship(
        back_populates="source_runs"
    )


class InventionSearchRun(Base):
    """Tracks an M5 prior-art discovery run for an invention."""

    __tablename__ = "invention_search_runs"
    __table_args__ = (
        Index("ix_invention_search_runs_inv_created", "invention_id", text("created_at DESC")),
    )

    search_run_id: Mapped[uuid.UUID] = mapped_column(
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
        ForeignKey("analyses.analysis_id", ondelete="SET NULL"),
        nullable=True,
    )
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="pending", server_default=text("'pending'")
    )
    generated_queries: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    total_sources_found: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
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

    invention: Mapped["Invention"] = relationship()
    provider_runs: Mapped[list["AnalysisSourceRun"]] = relationship(
        back_populates="search_run", cascade="all, delete-orphan"
    )
    source_matches: Mapped[list["InventionSourceMatch"]] = relationship(
        back_populates="search_run", cascade="all, delete-orphan"
    )


class InventionSourceMatch(Base):
    """Links an invention discovery run to retrieved SourceDocument records with explainable relevance."""

    __tablename__ = "invention_source_matches"
    __table_args__ = (
        Index("ix_inv_source_matches_run_rank", "search_run_id", "rank_order"),
        Index("ix_inv_source_matches_inv", "invention_id"),
    )

    match_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    search_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("invention_search_runs.search_run_id", ondelete="CASCADE"),
        nullable=False,
    )
    invention_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventions.invention_id", ondelete="CASCADE"),
        nullable=False,
    )
    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("source_documents.source_id", ondelete="CASCADE"),
        nullable=False,
    )
    rank_order: Mapped[int] = mapped_column(Integer, nullable=False)
    relevance_score: Mapped[float] = mapped_column(nullable=False)
    relevance_percent: Mapped[int] = mapped_column(Integer, nullable=False)
    relevance_band: Mapped[str] = mapped_column(String(20), nullable=False)
    score_explanation: Mapped[str] = mapped_column(Text, nullable=False)
    matched_features: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONB, nullable=True
    )
    matched_keywords: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    search_run: Mapped["InventionSearchRun"] = relationship(
        back_populates="source_matches"
    )
    source_document: Mapped["SourceDocument"] = relationship()


class SystemLog(Base):
    """Operational and security audit logs (never stores plaintext secrets)."""

    __tablename__ = "system_logs"
    __table_args__ = (
        Index("ix_system_logs_created_at", text("created_at DESC")),
        Index("ix_system_logs_level", "level"),
    )

    log_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.user_id", ondelete="SET NULL"),
        nullable=True,
    )
    level: Mapped[str] = mapped_column(String(20), nullable=False)
    module: Mapped[str] = mapped_column(String(60), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    user: Mapped["User | None"] = relationship(back_populates="system_logs")
