"""Add M9.1 unified async analysis pipeline orchestration columns on analyses.

Revision ID: 0008_m9_pipeline_orchestration
Revises: 0007_m8_admin_learning_support
Create Date: 2026-11-25 22:50:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0008_m9_pipeline_orchestration"
down_revision: Union[str, None] = "0007_m8_admin_learning_support"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "analyses",
        sa.Column(
            "execution_mode",
            sa.String(length=20),
            server_default=sa.text("'standalone'"),
            nullable=False,
        ),
    )
    op.add_column(
        "analyses",
        sa.Column(
            "generate_report",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )
    op.add_column(
        "analyses",
        sa.Column(
            "completed_stages",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
    )
    op.add_column(
        "analyses",
        sa.Column(
            "stage_results",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
    )
    op.add_column(
        "analyses",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_check_constraint(
        "ck_analyses_execution_mode",
        "analyses",
        "execution_mode IN ('standalone', 'pipeline')",
    )
    op.create_index(
        "ix_analyses_execution_status",
        "analyses",
        ["invention_id", "execution_mode", "status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_analyses_execution_status", table_name="analyses")
    op.drop_constraint("ck_analyses_execution_mode", "analyses", type_="check")
    op.drop_column("analyses", "updated_at")
    op.drop_column("analyses", "stage_results")
    op.drop_column("analyses", "completed_stages")
    op.drop_column("analyses", "generate_report")
    op.drop_column("analyses", "execution_mode")
