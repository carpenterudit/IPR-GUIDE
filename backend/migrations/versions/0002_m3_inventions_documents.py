"""Add M3 structured invention submission fields and document SHA-256 checksum.

Revision ID: 0002_m3_inventions_documents
Revises: 0001_initial_schema
Create Date: 2026-11-25 20:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0002_m3_inventions_documents"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Extend inventions table for M3 structured submission form + draft/submitted/archived lifecycle
    op.add_column(
        "inventions",
        sa.Column("technical_field", sa.String(length=120), nullable=True),
    )
    op.add_column(
        "inventions",
        sa.Column("problem_statement", sa.Text(), nullable=True),
    )
    op.add_column(
        "inventions",
        sa.Column("proposed_solution", sa.Text(), nullable=True),
    )
    op.add_column(
        "inventions",
        sa.Column("key_features", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "inventions",
        sa.Column("advantages", sa.Text(), nullable=True),
    )
    op.add_column(
        "inventions",
        sa.Column("existing_technology", sa.Text(), nullable=True),
    )
    op.add_column(
        "inventions",
        sa.Column("keywords", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "inventions",
        sa.Column("inventor_info", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "inventions",
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'draft'"),
            nullable=False,
        ),
    )
    op.add_column(
        "inventions",
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_check_constraint(
        "ck_inventions_status",
        "inventions",
        "status IN ('draft', 'submitted', 'archived')",
    )
    op.create_index(
        "ix_inventions_user_status",
        "inventions",
        ["user_id", "status", sa.text("created_at DESC")],
        unique=False,
    )

    # Extend documents table with SHA-256 checksum and extraction_status constraint
    op.add_column(
        "documents",
        sa.Column(
            "sha256_checksum",
            sa.String(length=64),
            server_default=sa.text("''"),
            nullable=False,
        ),
    )
    op.alter_column("documents", "sha256_checksum", server_default=None)
    op.create_check_constraint(
        "ck_documents_extraction_status",
        "documents",
        "extraction_status IN ('pending', 'processing', 'completed', 'failed')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_documents_extraction_status", "documents", type_="check")
    op.drop_column("documents", "sha256_checksum")

    op.drop_index("ix_inventions_user_status", table_name="inventions")
    op.drop_constraint("ck_inventions_status", "inventions", type_="check")
    op.drop_column("inventions", "archived_at")
    op.drop_column("inventions", "status")
    op.drop_column("inventions", "inventor_info")
    op.drop_column("inventions", "keywords")
    op.drop_column("inventions", "existing_technology")
    op.drop_column("inventions", "advantages")
    op.drop_column("inventions", "key_features")
    op.drop_column("inventions", "proposed_solution")
    op.drop_column("inventions", "problem_statement")
    op.drop_column("inventions", "technical_field")
