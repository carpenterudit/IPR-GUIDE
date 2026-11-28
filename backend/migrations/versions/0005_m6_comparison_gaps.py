"""Add M6 comparison, gap detection, and recommendation metadata columns.

Revision ID: 0005_m6_comparison_gaps
Revises: 0004_m5_prior_art_discovery
Create Date: 2026-11-25 20:50:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0005_m6_comparison_gaps"
down_revision: Union[str, None] = "0004_m5_prior_art_discovery"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Extend comparisons for invention-scoped history, method tracking, and evidence references
    op.add_column(
        "comparisons",
        sa.Column("invention_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.execute(
        "UPDATE comparisons SET invention_id = analyses.invention_id "
        "FROM analyses WHERE comparisons.analysis_id = analyses.analysis_id"
    )
    op.alter_column("comparisons", "invention_id", nullable=False)
    op.create_foreign_key(
        "fk_comparisons_invention_id",
        "comparisons",
        "inventions",
        ["invention_id"],
        ["invention_id"],
        ondelete="CASCADE",
    )
    op.alter_column("comparisons", "analysis_id", nullable=True)
    op.drop_constraint("uq_comparisons_analysis_source", "comparisons", type_="unique")

    op.add_column(
        "comparisons",
        sa.Column("search_run_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_comparisons_search_run_id",
        "comparisons",
        "invention_search_runs",
        ["search_run_id"],
        ["search_run_id"],
        ondelete="SET NULL",
    )
    op.add_column(
        "comparisons",
        sa.Column(
            "comparison_method",
            sa.String(length=60),
            server_default=sa.text("'tfidf_cosine'"),
            nullable=False,
        ),
    )
    op.add_column(
        "comparisons",
        sa.Column("provider_used", sa.String(length=80), nullable=True),
    )
    op.add_column(
        "comparisons",
        sa.Column(
            "confidence_indicator",
            sa.String(length=20),
            server_default=sa.text("'medium'"),
            nullable=False,
        ),
    )
    op.create_check_constraint(
        "ck_comparisons_confidence_indicator",
        "comparisons",
        "confidence_indicator IN ('high', 'medium', 'low')",
    )
    op.add_column(
        "comparisons",
        sa.Column("feature_similarity_score", sa.Float(), nullable=True),
    )
    op.add_column(
        "comparisons",
        sa.Column("problem_solution_score", sa.Float(), nullable=True),
    )
    op.add_column(
        "comparisons",
        sa.Column("keyword_concept_score", sa.Float(), nullable=True),
    )
    op.add_column(
        "comparisons",
        sa.Column("overlapping_concepts", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "comparisons",
        sa.Column("evidence_references", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "comparisons",
        sa.Column("input_signature", sa.String(length=64), nullable=True),
    )
    op.create_index(
        "ix_comparisons_invention_created",
        "comparisons",
        ["invention_id", sa.text("created_at DESC")],
        unique=False,
    )
    op.create_index(
        "ix_comparisons_input_signature",
        "comparisons",
        ["input_signature"],
        unique=False,
    )

    # 2. Extend documentation_gaps with invention link, feature/reason metadata, and clarification questions
    op.add_column(
        "documentation_gaps",
        sa.Column("invention_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.execute(
        "UPDATE documentation_gaps SET invention_id = analyses.invention_id "
        "FROM analyses WHERE documentation_gaps.analysis_id = analyses.analysis_id"
    )
    op.alter_column("documentation_gaps", "invention_id", nullable=False)
    op.create_foreign_key(
        "fk_gaps_invention_id",
        "documentation_gaps",
        "inventions",
        ["invention_id"],
        ["invention_id"],
        ondelete="CASCADE",
    )
    op.alter_column("documentation_gaps", "analysis_id", nullable=True)
    op.add_column(
        "documentation_gaps",
        sa.Column("related_feature", sa.String(length=200), nullable=True),
    )
    op.add_column(
        "documentation_gaps",
        sa.Column("evidence_or_reason", sa.Text(), nullable=True),
    )
    op.add_column(
        "documentation_gaps",
        sa.Column("suggested_clarification_question", sa.Text(), nullable=True),
    )
    op.add_column(
        "documentation_gaps",
        sa.Column(
            "detection_method",
            sa.String(length=30),
            server_default=sa.text("'deterministic'"),
            nullable=False,
        ),
    )
    op.create_check_constraint(
        "ck_gaps_detection_method",
        "documentation_gaps",
        "detection_method IN ('ai', 'deterministic')",
    )
    op.add_column(
        "documentation_gaps",
        sa.Column("provider_used", sa.String(length=80), nullable=True),
    )
    op.create_index(
        "ix_gaps_invention_id",
        "documentation_gaps",
        ["invention_id"],
        unique=False,
    )

    # 3. Extend recommendations with invention link, type, AI attribution, and provider metadata
    op.add_column(
        "recommendations",
        sa.Column("invention_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.execute(
        "UPDATE recommendations SET invention_id = analyses.invention_id "
        "FROM analyses WHERE recommendations.analysis_id = analyses.analysis_id"
    )
    op.alter_column("recommendations", "invention_id", nullable=False)
    op.create_foreign_key(
        "fk_recommendations_invention_id",
        "recommendations",
        "inventions",
        ["invention_id"],
        ["invention_id"],
        ondelete="CASCADE",
    )
    op.alter_column("recommendations", "analysis_id", nullable=True)
    op.add_column(
        "recommendations",
        sa.Column(
            "recommendation_type",
            sa.String(length=60),
            server_default=sa.text("'documentation_clarification'"),
            nullable=False,
        ),
    )
    op.add_column(
        "recommendations",
        sa.Column("related_feature", sa.String(length=200), nullable=True),
    )
    op.add_column(
        "recommendations",
        sa.Column(
            "detection_method",
            sa.String(length=30),
            server_default=sa.text("'deterministic'"),
            nullable=False,
        ),
    )
    op.create_check_constraint(
        "ck_recommendations_detection_method",
        "recommendations",
        "detection_method IN ('ai', 'deterministic')",
    )
    op.add_column(
        "recommendations",
        sa.Column(
            "is_ai_generated",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )
    op.add_column(
        "recommendations",
        sa.Column("provider_used", sa.String(length=80), nullable=True),
    )
    op.create_index(
        "ix_recommendations_invention_id",
        "recommendations",
        ["invention_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_recommendations_invention_id", table_name="recommendations")
    op.drop_column("recommendations", "provider_used")
    op.drop_column("recommendations", "is_ai_generated")
    op.drop_constraint("ck_recommendations_detection_method", "recommendations", type_="check")
    op.drop_column("recommendations", "detection_method")
    op.drop_column("recommendations", "related_feature")
    op.drop_column("recommendations", "recommendation_type")
    op.alter_column("recommendations", "analysis_id", nullable=False)
    op.drop_constraint("fk_recommendations_invention_id", "recommendations", type_="foreignkey")
    op.drop_column("recommendations", "invention_id")

    op.drop_index("ix_gaps_invention_id", table_name="documentation_gaps")
    op.drop_column("documentation_gaps", "provider_used")
    op.drop_constraint("ck_gaps_detection_method", "documentation_gaps", type_="check")
    op.drop_column("documentation_gaps", "detection_method")
    op.drop_column("documentation_gaps", "suggested_clarification_question")
    op.drop_column("documentation_gaps", "evidence_or_reason")
    op.drop_column("documentation_gaps", "related_feature")
    op.alter_column("documentation_gaps", "analysis_id", nullable=False)
    op.drop_constraint("fk_gaps_invention_id", "documentation_gaps", type_="foreignkey")
    op.drop_column("documentation_gaps", "invention_id")

    op.drop_index("ix_comparisons_input_signature", table_name="comparisons")
    op.drop_index("ix_comparisons_invention_created", table_name="comparisons")
    op.drop_column("comparisons", "input_signature")
    op.drop_column("comparisons", "evidence_references")
    op.drop_column("comparisons", "overlapping_concepts")
    op.drop_column("comparisons", "keyword_concept_score")
    op.drop_column("comparisons", "problem_solution_score")
    op.drop_column("comparisons", "feature_similarity_score")
    op.drop_constraint("ck_comparisons_confidence_indicator", "comparisons", type_="check")
    op.drop_column("comparisons", "confidence_indicator")
    op.drop_column("comparisons", "provider_used")
    op.drop_column("comparisons", "comparison_method")
    op.drop_constraint("fk_comparisons_search_run_id", "comparisons", type_="foreignkey")
    op.drop_column("comparisons", "search_run_id")
    op.create_unique_constraint(
        "uq_comparisons_analysis_source", "comparisons", ["analysis_id", "source_id"]
    )
    op.alter_column("comparisons", "analysis_id", nullable=False)
    op.drop_constraint("fk_comparisons_invention_id", "comparisons", type_="foreignkey")
    op.drop_column("comparisons", "invention_id")
