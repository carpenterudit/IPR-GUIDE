"""Extend reports table for M7 invention-scoped PDF report generation and private storage metadata.

Revision ID: 0006_m7_reports
Revises: 0005_m6_comparison_gaps
Create Date: 2026-11-25 21:15:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0006_m7_reports"
down_revision: Union[str, None] = "0005_m6_comparison_gaps"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Allow invention-level reports even before an M4 analysis run and support multiple report versions
    op.drop_constraint("reports_analysis_id_key", "reports", type_="unique")
    op.drop_constraint("reports_analysis_id_fkey", "reports", type_="foreignkey")
    op.alter_column("reports", "analysis_id", nullable=True)
    op.create_foreign_key(
        "fk_reports_analysis_id",
        "reports",
        "analyses",
        ["analysis_id"],
        ["analysis_id"],
        ondelete="SET NULL",
    )

    op.add_column("reports", sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("reports", sa.Column("invention_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.execute(
        "UPDATE reports r SET invention_id = a.invention_id, user_id = i.user_id "
        "FROM analyses a JOIN inventions i ON a.invention_id = i.invention_id "
        "WHERE r.analysis_id = a.analysis_id"
    )
    op.alter_column("reports", "user_id", nullable=False)
    op.alter_column("reports", "invention_id", nullable=False)

    op.create_foreign_key(
        "fk_reports_user_id", "reports", "users", ["user_id"], ["user_id"], ondelete="CASCADE"
    )
    op.create_foreign_key(
        "fk_reports_invention_id",
        "reports",
        "inventions",
        ["invention_id"],
        ["invention_id"],
        ondelete="CASCADE",
    )

    op.add_column("reports", sa.Column("search_run_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_foreign_key(
        "fk_reports_search_run_id",
        "reports",
        "invention_search_runs",
        ["search_run_id"],
        ["search_run_id"],
        ondelete="SET NULL",
    )
    op.add_column(
        "reports",
        sa.Column(
            "report_title",
            sa.String(length=300),
            server_default=sa.text("'IPR Preliminary Research Report'"),
            nullable=False,
        ),
    )
    op.add_column(
        "reports",
        sa.Column(
            "mime_type",
            sa.String(length=100),
            server_default=sa.text("'application/pdf'"),
            nullable=False,
        ),
    )
    op.add_column(
        "reports",
        sa.Column(
            "generation_status",
            sa.String(length=30),
            server_default=sa.text("'completed'"),
            nullable=False,
        ),
    )
    op.create_check_constraint(
        "ck_reports_generation_status",
        "reports",
        "generation_status IN ('pending', 'completed', 'failed')",
    )
    op.add_column(
        "reports",
        sa.Column("report_version", sa.Integer(), server_default=sa.text("1"), nullable=False),
    )
    op.add_column(
        "reports",
        sa.Column("report_options", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column("reports", sa.Column("input_signature", sa.String(length=64), nullable=True))
    op.add_column("reports", sa.Column("sha256_checksum", sa.String(length=64), nullable=True))
    op.add_column("reports", sa.Column("page_count", sa.Integer(), nullable=True))
    op.add_column("reports", sa.Column("error_message", sa.Text(), nullable=True))
    op.alter_column("reports", "file_size_bytes", server_default=sa.text("0"))

    op.create_index(
        "ix_reports_invention_generated",
        "reports",
        ["invention_id", sa.text("generated_at DESC")],
        unique=False,
    )
    op.create_index("ix_reports_user_id", "reports", ["user_id"], unique=False)
    op.create_index("ix_reports_input_signature", "reports", ["input_signature"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_reports_input_signature", table_name="reports")
    op.drop_index("ix_reports_user_id", table_name="reports")
    op.drop_index("ix_reports_invention_generated", table_name="reports")
    op.alter_column("reports", "file_size_bytes", server_default=None)
    op.drop_column("reports", "error_message")
    op.drop_column("reports", "page_count")
    op.drop_column("reports", "sha256_checksum")
    op.drop_column("reports", "input_signature")
    op.drop_column("reports", "report_options")
    op.drop_column("reports", "report_version")
    op.drop_constraint("ck_reports_generation_status", "reports", type_="check")
    op.drop_column("reports", "generation_status")
    op.drop_column("reports", "mime_type")
    op.drop_column("reports", "report_title")
    op.drop_constraint("fk_reports_search_run_id", "reports", type_="foreignkey")
    op.drop_column("reports", "search_run_id")
    op.drop_constraint("fk_reports_invention_id", "reports", type_="foreignkey")
    op.drop_constraint("fk_reports_user_id", "reports", type_="foreignkey")
    op.drop_column("reports", "invention_id")
    op.drop_column("reports", "user_id")
    op.drop_constraint("fk_reports_analysis_id", "reports", type_="foreignkey")
    op.alter_column("reports", "analysis_id", nullable=False)
    op.create_foreign_key(
        "reports_analysis_id_fkey",
        "reports",
        "analyses",
        ["analysis_id"],
        ["analysis_id"],
        ondelete="CASCADE",
    )
    op.create_unique_constraint("reports_analysis_id_key", "reports", ["analysis_id"])
