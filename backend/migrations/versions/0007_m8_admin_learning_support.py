"""Add M8 admin_activity_logs, learning_topics/progress/bookmarks, and support_tickets/messages.

Revision ID: 0007_m8_admin_learning_support
Revises: 0006_m7_reports
Create Date: 2026-11-25 21:55:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0007_m8_admin_learning_support"
down_revision: Union[str, None] = "0006_m7_reports"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. admin_activity_logs
    op.create_table(
        "admin_activity_logs",
        sa.Column(
            "activity_id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("target_type", sa.String(length=40), nullable=False),
        sa.Column("target_id", sa.String(length=64), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("details_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.user_id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("activity_id"),
    )
    op.create_index(
        "ix_admin_activity_created",
        "admin_activity_logs",
        [sa.text("created_at DESC")],
        unique=False,
    )
    op.create_index("ix_admin_activity_actor", "admin_activity_logs", ["actor_user_id"], unique=False)
    op.create_index(
        "ix_admin_activity_target",
        "admin_activity_logs",
        ["target_type", "target_id"],
        unique=False,
    )

    # 2. learning_topics
    op.create_table(
        "learning_topics",
        sa.Column(
            "topic_id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("slug", sa.String(length=140), nullable=False),
        sa.Column("title", sa.String(length=220), nullable=False),
        sa.Column("category", sa.String(length=80), nullable=False),
        sa.Column("level", sa.String(length=20), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("content_sections", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "estimated_read_minutes",
            sa.Integer(),
            server_default=sa.text("5"),
            nullable=False,
        ),
        sa.Column("authoritative_sources", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("related_topic_slugs", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("sort_order", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("is_published", sa.Boolean(), server_default=sa.text("true"), nullable=False),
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
        sa.CheckConstraint(
            "level IN ('beginner', 'intermediate', 'advanced')",
            name="ck_learning_topics_level",
        ),
        sa.PrimaryKeyConstraint("topic_id"),
        sa.UniqueConstraint("slug"),
    )
    op.create_index("ix_learning_topics_category", "learning_topics", ["category"], unique=False)
    op.create_index("ix_learning_topics_sort", "learning_topics", ["sort_order"], unique=False)

    # 3. learning_progress
    op.create_table(
        "learning_progress",
        sa.Column(
            "progress_id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("topic_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'in_progress'"),
            nullable=False,
        ),
        sa.Column("progress_percent", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column(
            "last_viewed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('not_started', 'in_progress', 'completed')",
            name="ck_learning_progress_status",
        ),
        sa.CheckConstraint("progress_percent BETWEEN 0 AND 100", name="ck_learning_progress_percent"),
        sa.ForeignKeyConstraint(["topic_id"], ["learning_topics.topic_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("progress_id"),
        sa.UniqueConstraint("user_id", "topic_id", name="uq_learning_progress_user_topic"),
    )
    op.create_index(
        "ix_learning_progress_user_viewed",
        "learning_progress",
        ["user_id", sa.text("last_viewed_at DESC")],
        unique=False,
    )

    # 4. learning_bookmarks
    op.create_table(
        "learning_bookmarks",
        sa.Column(
            "bookmark_id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("topic_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["topic_id"], ["learning_topics.topic_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("bookmark_id"),
        sa.UniqueConstraint("user_id", "topic_id", name="uq_learning_bookmark_user_topic"),
    )
    op.create_index("ix_learning_bookmark_user", "learning_bookmarks", ["user_id"], unique=False)

    # 5. support_tickets
    op.create_table(
        "support_tickets",
        sa.Column(
            "ticket_id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("ticket_number", sa.String(length=32), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("assigned_admin_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("subject", sa.String(length=250), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("category", sa.String(length=50), nullable=False),
        sa.Column(
            "priority",
            sa.String(length=20),
            server_default=sa.text("'medium'"),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.String(length=30),
            server_default=sa.text("'Open'"),
            nullable=False,
        ),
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
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "category IN ('Account', 'Invention Submission', 'AI Analysis', "
            "'Prior-Art Discovery', 'Similarity Comparison', 'PDF Reports', "
            "'Technical Issue', 'Other')",
            name="ck_support_tickets_category",
        ),
        sa.CheckConstraint(
            "priority IN ('low', 'medium', 'high', 'urgent')",
            name="ck_support_tickets_priority",
        ),
        sa.CheckConstraint(
            "status IN ('Open', 'In Progress', 'Waiting for User', 'Resolved', 'Closed')",
            name="ck_support_tickets_status",
        ),
        sa.ForeignKeyConstraint(["assigned_admin_id"], ["users.user_id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("ticket_id"),
        sa.UniqueConstraint("ticket_number"),
    )
    op.create_index(
        "ix_support_tickets_user_created",
        "support_tickets",
        ["user_id", sa.text("created_at DESC")],
        unique=False,
    )
    op.create_index(
        "ix_support_tickets_status_priority",
        "support_tickets",
        ["status", "priority"],
        unique=False,
    )

    # 6. support_ticket_messages
    op.create_table(
        "support_ticket_messages",
        sa.Column(
            "message_id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("ticket_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sender_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("sender_role", sa.String(length=20), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("attachment_file_name", sa.String(length=255), nullable=True),
        sa.Column("attachment_storage_key", sa.String(length=255), nullable=True),
        sa.Column("attachment_mime_type", sa.String(length=120), nullable=True),
        sa.Column("attachment_size_bytes", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "sender_role IN ('user', 'admin')",
            name="ck_support_ticket_messages_sender_role",
        ),
        sa.ForeignKeyConstraint(["sender_user_id"], ["users.user_id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["ticket_id"], ["support_tickets.ticket_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("message_id"),
    )
    op.create_index(
        "ix_support_ticket_messages_ticket",
        "support_ticket_messages",
        ["ticket_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_support_ticket_messages_ticket", table_name="support_ticket_messages")
    op.drop_table("support_ticket_messages")

    op.drop_index("ix_support_tickets_status_priority", table_name="support_tickets")
    op.drop_index("ix_support_tickets_user_created", table_name="support_tickets")
    op.drop_table("support_tickets")

    op.drop_index("ix_learning_bookmark_user", table_name="learning_bookmarks")
    op.drop_table("learning_bookmarks")

    op.drop_index("ix_learning_progress_user_viewed", table_name="learning_progress")
    op.drop_table("learning_progress")

    op.drop_index("ix_learning_topics_sort", table_name="learning_topics")
    op.drop_index("ix_learning_topics_category", table_name="learning_topics")
    op.drop_table("learning_topics")

    op.drop_index("ix_admin_activity_target", table_name="admin_activity_logs")
    op.drop_index("ix_admin_activity_actor", table_name="admin_activity_logs")
    op.drop_index("ix_admin_activity_created", table_name="admin_activity_logs")
    op.drop_table("admin_activity_logs")
