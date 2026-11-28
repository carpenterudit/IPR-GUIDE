"""Tests for real PostgreSQL connectivity and Alembic migration configuration."""

from __future__ import annotations

from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect

from app.core.database import check_postgres_connection
from tests.conftest import get_postgres_test_url
from tests.test_models import EXPECTED_TABLES

BACKEND_DIR = Path(__file__).resolve().parent.parent


def test_alembic_configuration_and_migrations_present() -> None:
    alembic_ini = BACKEND_DIR / "alembic.ini"
    assert alembic_ini.exists()

    cfg = Config(str(alembic_ini))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    script = ScriptDirectory.from_config(cfg)
    revisions = list(script.walk_revisions())
    assert len(revisions) >= 1, "At least one initial Alembic migration must exist."


def test_postgres_connectivity_and_schema_if_available() -> None:
    url = get_postgres_test_url()
    assert "sqlite" not in url.lower()

    engine = create_engine(
        url,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 2},
    )
    try:
        ok, state = check_postgres_connection(engine)
        if not ok:
            pytest.skip(
                f"PostgreSQL server is not reachable at configured URL ({state}); "
                "not substituting SQLite."
            )
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
        assert EXPECTED_TABLES.issubset(tables), (
            f"Missing migrated tables in PostgreSQL: {EXPECTED_TABLES - tables}"
        )
    finally:
        engine.dispose()
