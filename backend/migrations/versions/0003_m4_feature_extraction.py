"""Add M4 AI feature extraction metadata columns on analyses and extracted_features.

Revision ID: 0003_m4_feature_extraction
Revises: 0002_m3_inventions_documents
Create Date: 2026-11-25 20:20:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0003_m4_feature_extraction"
down_revision: Union[str, None] = "0002_m3_inventions_documents"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("analyses", sa.Column("input_hash", sa.String(length=64), nullable=True))
    op.add_column(
        "analyses", sa.Column("extraction_method", sa.String(length=30), nullable=True)
    )
    op.add_column(
        "analyses",
        sa.Column(
            "is_fallback",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )
    op.add_column(
        "analyses",
        sa.Column(
            "structured_extraction",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
    )
    op.create_index("ix_analyses_input_hash", "analyses", ["input_hash"], unique=False)

    op.add_column(
        "extracted_features",
        sa.Column(
            "feature_name",
            sa.String(length=200),
            server_default=sa.text("''"),
            nullable=False,
        ),
    )
    op.alter_column("extracted_features", "feature_name", server_default=None)
    op.add_column(
        "extracted_features",
        sa.Column("evidence_text", sa.Text(), nullable=True),
    )
    op.add_column(
        "extracted_features",
        sa.Column("source_reference", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "extracted_features",
        sa.Column(
            "confidence_score",
            sa.Float(),
            server_default=sa.text("0.75"),
            nullable=False,
        ),
    )
    op.add_column(
        "extracted_features",
        sa.Column(
            "extraction_method",
            sa.String(length=30),
            server_default=sa.text("'deterministic'"),
            nullable=False,
        ),
    )
    op.create_check_constraint(
        "ck_extracted_features_confidence",
        "extracted_features",
        "confidence_score >= 0.0 AND confidence_score <= 1.0",
    )
    op.create_check_constraint(
        "ck_extracted_features_method",
        "extracted_features",
        "extraction_method IN ('ai', 'deterministic')",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_extracted_features_method", "extracted_features", type_="check"
    )
    op.drop_constraint(
        "ck_extracted_features_confidence", "extracted_features", type_="check"
    )
    op.drop_column("extracted_features", "extraction_method")
    op.drop_column("extracted_features", "confidence_score")
    op.drop_column("extracted_features", "source_reference")
    op.drop_column("extracted_features", "evidence_text")
    op.drop_column("extracted_features", "feature_name")

    op.drop_index("ix_analyses_input_hash", table_name="analyses")
    op.drop_column("analyses", "structured_extraction")
    op.drop_column("analyses", "is_fallback")
    op.drop_column("analyses", "extraction_method")
    op.drop_column("analyses", "input_hash")
