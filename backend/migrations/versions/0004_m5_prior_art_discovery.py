"""Add M5 DOI index, invention_search_runs, and invention_source_matches.

Revision ID: 0004_m5_prior_art_discovery
Revises: 0003_m4_feature_extraction
Create Date: 2026-11-25 20:35:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0004_m5_prior_art_discovery"
down_revision: Union[str, None] = "0003_m4_feature_extraction"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Add indexed DOI on source_documents
    op.add_column("source_documents", sa.Column("doi", sa.String(length=160), nullable=True))
    op.create_index("ix_source_documents_doi", "source_documents", ["doi"], unique=False)

    # 2. Create invention_search_runs
    op.create_table(
        "invention_search_runs",
        sa.Column(
            "search_run_id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("invention_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("analysis_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "status",
            sa.String(length=30),
            server_default=sa.text("'pending'"),
            nullable=False,
        ),
        sa.Column("generated_queries", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "total_sources_found",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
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
        sa.ForeignKeyConstraint(["analysis_id"], ["analyses.analysis_id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["invention_id"], ["inventions.invention_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("search_run_id"),
    )
    op.create_index(
        "ix_invention_search_runs_inv_created",
        "invention_search_runs",
        ["invention_id", sa.text("created_at DESC")],
        unique=False,
    )

    # 3. Link analysis_source_runs to invention_search_runs (and allow nullable analysis_id)
    op.alter_column("analysis_source_runs", "analysis_id", nullable=True)
    op.add_column(
        "analysis_source_runs",
        sa.Column("search_run_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_source_runs_search_run_id",
        "analysis_source_runs",
        "invention_search_runs",
        ["search_run_id"],
        ["search_run_id"],
        ondelete="CASCADE",
    )
    op.create_index(
        "ix_source_runs_search_run_id",
        "analysis_source_runs",
        ["search_run_id"],
        unique=False,
    )

    # 4. Create invention_source_matches
    op.create_table(
        "invention_source_matches",
        sa.Column(
            "match_id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("search_run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("invention_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("rank_order", sa.Integer(), nullable=False),
        sa.Column("relevance_score", sa.Float(), nullable=False),
        sa.Column("relevance_percent", sa.Integer(), nullable=False),
        sa.Column("relevance_band", sa.String(length=20), nullable=False),
        sa.Column("score_explanation", sa.Text(), nullable=False),
        sa.Column("matched_features", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("matched_keywords", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["invention_id"], ["inventions.invention_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["search_run_id"], ["invention_search_runs.search_run_id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["source_id"], ["source_documents.source_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("match_id"),
    )
    op.create_index(
        "ix_inv_source_matches_run_rank",
        "invention_source_matches",
        ["search_run_id", "rank_order"],
        unique=False,
    )
    op.create_index(
        "ix_inv_source_matches_inv",
        "invention_source_matches",
        ["invention_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_inv_source_matches_inv", table_name="invention_source_matches")
    op.drop_index("ix_inv_source_matches_run_rank", table_name="invention_source_matches")
    op.drop_table("invention_source_matches")

    op.drop_index("ix_source_runs_search_run_id", table_name="analysis_source_runs")
    op.drop_constraint(
        "fk_source_runs_search_run_id", "analysis_source_runs", type_="foreignkey"
    )
    op.drop_column("analysis_source_runs", "search_run_id")
    op.alter_column("analysis_source_runs", "analysis_id", nullable=False)

    op.drop_index(
        "ix_invention_search_runs_inv_created", table_name="invention_search_runs"
    )
    op.drop_table("invention_search_runs")

    op.drop_index("ix_source_documents_doi", table_name="source_documents")
    op.drop_column("source_documents", "doi")
