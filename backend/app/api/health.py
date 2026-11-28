"""Health check endpoints reporting application, PostgreSQL, and Redis connectivity."""

from __future__ import annotations

from fastapi import APIRouter, status
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.database import check_postgres_connection
from app.core.redis import redis_manager
from app.schemas.health import HealthResponse, HealthServicesStatus

router = APIRouter(tags=["Health"])


async def _evaluate_health() -> tuple[int, HealthResponse]:
    settings = get_settings()
    db_ok, db_state = check_postgres_connection()
    redis_ok, redis_state = await redis_manager.ping()

    if not db_ok:
        overall = "unhealthy"
        http_status = status.HTTP_503_SERVICE_UNAVAILABLE
    elif not redis_ok:
        overall = "degraded"
        http_status = status.HTTP_200_OK
    else:
        overall = "healthy"
        http_status = status.HTTP_200_OK

    payload = HealthResponse(
        status=overall,
        application=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        services=HealthServicesStatus(
            postgresql="connected" if db_ok else "unavailable",
            redis=redis_state if redis_state in {"connected", "unavailable", "degraded", "uninitialized"} else "unavailable",
        ),
    )
    return http_status, payload


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Check application, PostgreSQL, and Redis health",
)
async def health_check() -> JSONResponse:
    """Return dependency health status without exposing credentials or secrets."""
    http_status, payload = await _evaluate_health()
    return JSONResponse(status_code=http_status, content=payload.model_dump())
