"""Add M9.4 data_sources health columns, system_logs module index, and canonical provider seeds.

Revision ID: 0009_m9_admin_sources_logs_meta
Revises: 0008_m9_pipeline_orchestration
Create Date: 2026-11-26 11:25:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0009_m9_admin_sources_logs_meta"
down_revision: Union[str, None] = "0008_m9_pipeline_orchestration"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "data_sources",
        sa.Column("last_health_checked_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "data_sources",
        sa.Column("last_health_error", sa.Text(), nullable=True),
    )
    op.create_check_constraint(
        "ck_data_sources_max_results",
        "data_sources",
        "max_results BETWEEN 1 AND 25",
    )
    op.create_check_constraint(
        "ck_data_sources_timeout_seconds",
        "data_sources",
        "timeout_seconds BETWEEN 2 AND 60",
    )
    op.create_index(
        "ix_system_logs_module",
        "system_logs",
        ["module"],
        unique=False,
    )

    op.execute(
        sa.text(
            """
            INSERT INTO data_sources (
                provider_key, display_name, source_type, is_enabled,
                requires_api_key, max_results, timeout_seconds, base_url
            )
            VALUES
                ('openalex', 'OpenAlex', 'research_paper', true, false, 8, 12, 'https://api.openalex.org/works'),
                ('crossref', 'Crossref', 'research_paper', true, false, 8, 12, 'https://api.crossref.org/works'),
                ('arxiv', 'arXiv', 'preprint', true, false, 8, 12, 'https://export.arxiv.org/api/query'),
                ('patentsview', 'USPTO PatentsView', 'patent', false, true, 8, 12, 'https://search.patentsview.org/api/v1/patent/'),
                ('demo_patent_corpus', 'Demo Patent Corpus', 'local_corpus', true, false, 8, 5, NULL)
            ON CONFLICT (provider_key) DO NOTHING;
            """
        )
    )


def downgrade() -> None:
    op.drop_index("ix_system_logs_module", table_name="system_logs")
    op.drop_constraint("ck_data_sources_timeout_seconds", "data_sources", type_="check")
    op.drop_constraint("ck_data_sources_max_results", "data_sources", type_="check")
    op.drop_column("data_sources", "last_health_error")
    op.drop_column("data_sources", "last_health_checked_at")
