"""Tests for FastAPI initialization, root endpoint, and health endpoint behavior."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.main import app


def test_fastapi_app_metadata() -> None:
    assert app.title == "IPR Guide"
    assert app.docs_url == "/docs"
    openapi_paths = set(app.openapi()["paths"].keys())
    assert "/" in openapi_paths
    assert "/health" in openapi_paths
    assert "/api/v1/health" in openapi_paths


def test_root_endpoint(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "IPR Guide"
    assert body["status"] == "running"
    assert body["docs_url"] == "/docs"
    assert body["health_url"] == "/api/v1/health"


def test_health_endpoints_healthy_when_dependencies_up(client: TestClient) -> None:
    with (
        patch("app.api.health.check_postgres_connection", return_value=(True, "connected")),
        patch("app.api.health.redis_manager.ping", new=AsyncMock(return_value=(True, "connected"))),
    ):
        for path in ("/health", "/api/v1/health"):
            res = client.get(path)
            assert res.status_code == 200
            data = res.json()
            assert data["status"] == "healthy"
            assert data["services"]["postgresql"] == "connected"
            assert data["services"]["redis"] == "connected"


def test_health_degraded_when_redis_unavailable(client: TestClient) -> None:
    with (
        patch("app.api.health.check_postgres_connection", return_value=(True, "connected")),
        patch("app.api.health.redis_manager.ping", new=AsyncMock(return_value=(False, "unavailable"))),
    ):
        res = client.get("/api/v1/health")
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == "degraded"
        assert data["services"]["postgresql"] == "connected"
        assert data["services"]["redis"] == "unavailable"


def test_health_unhealthy_503_when_postgres_unavailable(client: TestClient) -> None:
    with (
        patch("app.api.health.check_postgres_connection", return_value=(False, "unavailable")),
        patch("app.api.health.redis_manager.ping", new=AsyncMock(return_value=(True, "connected"))),
    ):
        res = client.get("/api/v1/health")
        assert res.status_code == 503
        data = res.json()
        assert data["status"] == "unhealthy"
        assert data["services"]["postgresql"] == "unavailable"
        assert "password" not in res.text.lower()
        assert "postgresql+" not in res.text.lower()
