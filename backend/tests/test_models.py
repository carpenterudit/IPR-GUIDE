"""Tests verifying all 16 SQLAlchemy 2.0 PostgreSQL models and metadata."""

from __future__ import annotations

from sqlalchemy.dialects.postgresql import JSONB, UUID

from app.models import Base

EXPECTED_TABLES = {
    "users",
    "refresh_tokens",
    "password_reset_tokens",
    "auth_rate_limit_events",
    "inventions",
    "documents",
    "analyses",
    "extracted_features",
    "source_documents",
    "comparisons",
    "documentation_gaps",
    "recommendations",
    "reports",
    "data_sources",
    "analysis_source_runs",
    "invention_search_runs",
    "invention_source_matches",
    "system_logs",
    "admin_activity_logs",
    "learning_topics",
    "learning_progress",
    "learning_bookmarks",
    "support_tickets",
    "support_ticket_messages",
}


def test_all_models_registered_on_metadata() -> None:
    registered = set(Base.metadata.tables.keys())
    assert registered == EXPECTED_TABLES
    assert len(registered) == 24


def test_postgresql_uuid_jsonb_and_foreign_keys() -> None:
    users_tbl = Base.metadata.tables["users"]
    assert isinstance(users_tbl.c.user_id.type, UUID)
    assert users_tbl.c.email.unique is True

    analyses_tbl = Base.metadata.tables["analyses"]
    assert isinstance(analyses_tbl.c.search_keywords.type, JSONB)
    assert isinstance(analyses_tbl.c.warnings.type, JSONB)
    fk_targets = {fk.column.table.name for fk in analyses_tbl.foreign_keys}
    assert "inventions" in fk_targets

    comparisons_tbl = Base.metadata.tables["comparisons"]
    comp_fks = {fk.column.table.name for fk in comparisons_tbl.foreign_keys}
    assert comp_fks == {"inventions", "analyses", "source_documents", "invention_search_runs"}

    gaps_tbl = Base.metadata.tables["documentation_gaps"]
    gap_fks = {fk.column.table.name for fk in gaps_tbl.foreign_keys}
    assert gap_fks == {"inventions", "analyses"}

    recs_tbl = Base.metadata.tables["recommendations"]
    rec_fks = {fk.column.table.name for fk in recs_tbl.foreign_keys}
    assert rec_fks == {"inventions", "analyses", "documentation_gaps"}

    reports_tbl = Base.metadata.tables["reports"]
    rep_fks = {fk.column.table.name for fk in reports_tbl.foreign_keys}
    assert rep_fks == {"users", "inventions", "analyses", "invention_search_runs"}
