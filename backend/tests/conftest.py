"""Shared pytest fixtures for M1 infrastructure tests."""

from __future__ import annotations

import os
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="session")
def client() -> Generator[TestClient, None, None]:
    """Provide a FastAPI TestClient without silently substituting SQLite."""
    with TestClient(app) as test_client:
        yield test_client


def get_postgres_test_url() -> str:
    """Return configured PostgreSQL URL for integration tests."""
    return os.getenv("TEST_DATABASE_URL") or os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg://ipr_user:ipr_pass@127.0.0.1:5432/ipr_guide",
    )
