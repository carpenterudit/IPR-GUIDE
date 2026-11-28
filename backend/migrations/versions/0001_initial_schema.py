"""Initial PostgreSQL schema for all 16 IPR Guide tables.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-11-25 15:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. users
    op.create_table(
        "users",
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("role", sa.String(length=20), server_default=sa.text("'user'"), nullable=False),
        sa.Column(
            "user_category",
            sa.String(length=40),
            server_default=sa.text("'inventor'"),
            nullable=False,
        ),
        sa.Column("organization", sa.String(length=160), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("role IN ('user', 'admin')", name="ck_users_role"),
        sa.PrimaryKeyConstraint("user_id"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    # 2. refresh_tokens
    op.create_table(
        "refresh_tokens",
        sa.Column(
            "token_id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("family_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("replaced_by_token_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("ip_address", sa.String(length=45), nullable=True),
        sa.Column("user_agent", sa.String(length=300), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["replaced_by_token_id"], ["refresh_tokens.token_id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("token_id"),
        sa.UniqueConstraint("token_hash"),
    )
    op.create_index("ix_refresh_tokens_expires_at", "refresh_tokens", ["expires_at"], unique=False)
    op.create_index("ix_refresh_tokens_family_id", "refresh_tokens", ["family_id"], unique=False)
    op.create_index("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"], unique=False)

    # 3. password_reset_tokens
    op.create_table(
        "password_reset_tokens",
        sa.Column(
            "reset_id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("reset_id"),
        sa.UniqueConstraint("token_hash"),
    )
    op.create_index("ix_password_reset_user_id", "password_reset_tokens", ["user_id"], unique=False)

    # 4. auth_rate_limit_events
    op.create_table(
        "auth_rate_limit_events",
        sa.Column(
            "event_id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("scope_type", sa.String(length=16), nullable=False),
        sa.Column("scope_key", sa.String(length=128), nullable=False),
        sa.Column("endpoint", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("scope_type IN ('ip', 'account')", name="ck_rl_events_scope_type"),
        sa.PrimaryKeyConstraint("event_id"),
    )
    op.create_index("ix_rl_expires_at", "auth_rate_limit_events", ["expires_at"], unique=False)
    op.create_index(
        "ix_rl_lookup",
        "auth_rate_limit_events",
        ["endpoint", "scope_type", "scope_key", sa.text("created_at DESC")],
        unique=False,
    )

    # 5. inventions
    op.create_table(
        "inventions",
        sa.Column(
            "invention_id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=250), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("technical_domain", sa.String(length=120), nullable=True),
        sa.Column("extracted_combined_text", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("invention_id"),
    )
    op.create_index(
        "ix_inventions_user_created",
        "inventions",
        ["user_id", sa.text("created_at DESC")],
        unique=False,
    )

    # 6. documents
    op.create_table(
        "documents",
        sa.Column(
            "document_id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("invention_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column("file_type", sa.String(length=20), nullable=False),
        sa.Column("mime_type", sa.String(length=120), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("storage_key", sa.String(length=255), nullable=False),
        sa.Column(
            "extraction_status",
            sa.String(length=20),
            server_default=sa.text("'pending'"),
            nullable=False,
        ),
        sa.Column("extraction_method", sa.String(length=30), nullable=True),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column("extracted_text", sa.Text(), nullable=True),
        sa.Column("extraction_error", sa.Text(), nullable=True),
        sa.Column(
            "uploaded_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("file_type IN ('pdf', 'docx', 'txt')", name="ck_documents_file_type"),
        sa.CheckConstraint(
            "file_size_bytes > 0 AND file_size_bytes <= 10485760",
            name="ck_documents_file_size",
        ),
        sa.ForeignKeyConstraint(["invention_id"], ["inventions.invention_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("document_id"),
        sa.UniqueConstraint("storage_key"),
    )
    op.create_index("ix_documents_invention_id", "documents", ["invention_id"], unique=False)

    # 7. analyses
    op.create_table(
        "analyses",
        sa.Column(
            "analysis_id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("invention_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(length=30), server_default=sa.text("'queued'"), nullable=False),
        sa.Column(
            "current_stage",
            sa.String(length=40),
            server_default=sa.text("'queued'"),
            nullable=False,
        ),
        sa.Column("progress_percent", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("ai_summary", sa.Text(), nullable=True),
        sa.Column("search_keywords", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("completeness_score", sa.Integer(), nullable=True),
        sa.Column("llm_provider_used", sa.String(length=60), nullable=True),
        sa.Column("warnings", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("progress_percent BETWEEN 0 AND 100", name="ck_analyses_progress_percent"),
        sa.CheckConstraint(
            "completeness_score IS NULL OR completeness_score BETWEEN 0 AND 100",
            name="ck_analyses_completeness_score",
        ),
        sa.ForeignKeyConstraint(["invention_id"], ["inventions.invention_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("analysis_id"),
    )
    op.create_index(
        "ix_analyses_invention_created",
        "analyses",
        ["invention_id", sa.text("created_at DESC")],
        unique=False,
    )

    # 8. extracted_features
    op.create_table(
        "extracted_features",
        sa.Column(
            "feature_id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("analysis_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("feature_code", sa.String(length=16), nullable=False),
        sa.Column("feature_text", sa.Text(), nullable=False),
        sa.Column("feature_type", sa.String(length=40), nullable=False),
        sa.Column(
            "importance",
            sa.String(length=20),
            server_default=sa.text("'medium'"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["analysis_id"], ["analyses.analysis_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("feature_id"),
    )
    op.create_index(
        "ix_extracted_features_analysis_id", "extracted_features", ["analysis_id"], unique=False
    )

    # 9. source_documents
    op.create_table(
        "source_documents",
        sa.Column(
            "source_id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("source_provider", sa.String(length=40), nullable=False),
        sa.Column("source_type", sa.String(length=30), nullable=False),
        sa.Column("external_id", sa.String(length=160), nullable=True),
        sa.Column("publication_number", sa.String(length=120), nullable=True),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("abstract", sa.Text(), nullable=True),
        sa.Column("authors_or_assignees", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("publication_date", sa.String(length=30), nullable=True),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("is_demo_data", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("raw_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "retrieved_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("source_id"),
    )
    op.create_index("ix_source_docs_pub_num", "source_documents", ["publication_number"], unique=False)
    op.create_index(
        "uq_source_documents_provider_ext_id",
        "source_documents",
        ["source_provider", "external_id"],
        unique=True,
        postgresql_where=sa.text("external_id IS NOT NULL"),
    )

    # 10. comparisons
    op.create_table(
        "comparisons",
        sa.Column(
            "comparison_id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("analysis_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("rank_order", sa.Integer(), nullable=False),
        sa.Column("semantic_score", sa.Float(), nullable=False),
        sa.Column("model_estimate_percent", sa.Integer(), nullable=False),
        sa.Column("similarity_band", sa.String(length=20), nullable=False),
        sa.Column("findings", sa.Text(), nullable=False),
        sa.Column("matched_features", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("differences", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("further_investigation", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("evidence_excerpts", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("is_ai_generated", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("semantic_score BETWEEN 0.0 AND 1.0", name="ck_comparisons_semantic_score"),
        sa.CheckConstraint(
            "model_estimate_percent BETWEEN 0 AND 100", name="ck_comparisons_model_estimate"
        ),
        sa.CheckConstraint(
            "similarity_band IN ('High', 'Moderate', 'Low')", name="ck_comparisons_similarity_band"
        ),
        sa.ForeignKeyConstraint(["analysis_id"], ["analyses.analysis_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_id"], ["source_documents.source_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("comparison_id"),
        sa.UniqueConstraint("analysis_id", "source_id", name="uq_comparisons_analysis_source"),
    )
    op.create_index(
        "ix_comparisons_analysis_rank", "comparisons", ["analysis_id", "rank_order"], unique=False
    )

    # 11. documentation_gaps
    op.create_table(
        "documentation_gaps",
        sa.Column(
            "gap_id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("analysis_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("category", sa.String(length=60), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("severity", sa.String(length=20), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("severity IN ('high', 'medium', 'low')", name="ck_gaps_severity"),
        sa.ForeignKeyConstraint(["analysis_id"], ["analyses.analysis_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("gap_id"),
    )
    op.create_index("ix_gaps_analysis_id", "documentation_gaps", ["analysis_id"], unique=False)

    # 12. recommendations
    op.create_table(
        "recommendations",
        sa.Column(
            "recommendation_id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("analysis_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("gap_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column(
            "priority",
            sa.String(length=20),
            server_default=sa.text("'medium'"),
            nullable=False,
        ),
        sa.Column("grounded_in_sources", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "priority IN ('high', 'medium', 'low')", name="ck_recommendations_priority"
        ),
        sa.ForeignKeyConstraint(["analysis_id"], ["analyses.analysis_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["gap_id"], ["documentation_gaps.gap_id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("recommendation_id"),
    )
    op.create_index(
        "ix_recommendations_analysis_id", "recommendations", ["analysis_id"], unique=False
    )

    # 13. reports
    op.create_table(
        "reports",
        sa.Column(
            "report_id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("analysis_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column("file_key", sa.String(length=255), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("report_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "generated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["analysis_id"], ["analyses.analysis_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("report_id"),
        sa.UniqueConstraint("analysis_id"),
        sa.UniqueConstraint("file_key"),
    )

    # 14. data_sources
    op.create_table(
        "data_sources",
        sa.Column(
            "source_config_id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("provider_key", sa.String(length=40), nullable=False),
        sa.Column("display_name", sa.String(length=100), nullable=False),
        sa.Column("source_type", sa.String(length=30), nullable=False),
        sa.Column("is_enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "requires_api_key", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column("max_results", sa.Integer(), server_default=sa.text("10"), nullable=False),
        sa.Column("timeout_seconds", sa.Integer(), server_default=sa.text("12"), nullable=False),
        sa.Column("base_url", sa.String(length=255), nullable=True),
        sa.Column("last_health_status", sa.String(length=30), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("source_config_id"),
        sa.UniqueConstraint("provider_key"),
    )

    # 15. analysis_source_runs
    op.create_table(
        "analysis_source_runs",
        sa.Column(
            "run_id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("analysis_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_config_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("provider_key", sa.String(length=40), nullable=False),
        sa.Column("query_used", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("results_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("error_detail", sa.Text(), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["analysis_id"], ["analyses.analysis_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["source_config_id"], ["data_sources.source_config_id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("run_id"),
    )
    op.create_index(
        "ix_source_runs_analysis_id", "analysis_source_runs", ["analysis_id"], unique=False
    )

    # 16. system_logs
    op.create_table(
        "system_logs",
        sa.Column(
            "log_id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("level", sa.String(length=20), nullable=False),
        sa.Column("module", sa.String(length=60), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("metadata_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("log_id"),
    )
    op.create_index(
        "ix_system_logs_created_at", "system_logs", [sa.text("created_at DESC")], unique=False
    )
    op.create_index("ix_system_logs_level", "system_logs", ["level"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_system_logs_level", table_name="system_logs")
    op.drop_index("ix_system_logs_created_at", table_name="system_logs")
    op.drop_table("system_logs")

    op.drop_index("ix_source_runs_analysis_id", table_name="analysis_source_runs")
    op.drop_table("analysis_source_runs")

    op.drop_table("data_sources")
    op.drop_table("reports")

    op.drop_index("ix_recommendations_analysis_id", table_name="recommendations")
    op.drop_table("recommendations")

    op.drop_index("ix_gaps_analysis_id", table_name="documentation_gaps")
    op.drop_table("documentation_gaps")

    op.drop_index("ix_comparisons_analysis_rank", table_name="comparisons")
    op.drop_table("comparisons")

    op.drop_index("uq_source_documents_provider_ext_id", table_name="source_documents")
    op.drop_index("ix_source_docs_pub_num", table_name="source_documents")
    op.drop_table("source_documents")

    op.drop_index("ix_extracted_features_analysis_id", table_name="extracted_features")
    op.drop_table("extracted_features")

    op.drop_index("ix_analyses_invention_created", table_name="analyses")
    op.drop_table("analyses")

    op.drop_index("ix_documents_invention_id", table_name="documents")
    op.drop_table("documents")

    op.drop_index("ix_inventions_user_created", table_name="inventions")
    op.drop_table("inventions")

    op.drop_index("ix_rl_lookup", table_name="auth_rate_limit_events")
    op.drop_index("ix_rl_expires_at", table_name="auth_rate_limit_events")
    op.drop_table("auth_rate_limit_events")

    op.drop_index("ix_password_reset_user_id", table_name="password_reset_tokens")
    op.drop_table("password_reset_tokens")

    op.drop_index("ix_refresh_tokens_user_id", table_name="refresh_tokens")
    op.drop_index("ix_refresh_tokens_family_id", table_name="refresh_tokens")
    op.drop_index("ix_refresh_tokens_expires_at", table_name="refresh_tokens")
    op.drop_table("refresh_tokens")

    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
