"""FastAPI application entrypoint for IPR Guide (M1 Core Infrastructure)."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.health import router as health_router
from app.api.v1.admin import router as admin_router
from app.api.v1.analyses import router as analyses_router
from app.api.v1.auth import router as auth_router
from app.api.v1.comparisons import router as comparisons_router
from app.api.v1.discovery import router as discovery_router
from app.api.v1.documents import router as documents_router
from app.api.v1.inventions import router as inventions_router
from app.api.v1.learning import router as learning_router
from app.api.v1.reports import router as reports_router
from app.api.v1.support import router as support_router
from app.api.v1.users import router as users_router
from app.core.config import get_settings
from app.core.database import SessionLocal, check_postgres_connection, engine
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.core.redis import redis_manager
from app.schemas.health import RootResponse
from app.services.analysis_orchestrator import recover_stale_pipelines

settings = get_settings()
configure_logging(debug=settings.debug)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Manage startup and graceful shutdown of PostgreSQL and Redis connections."""
    logger.info("Starting %s v%s (%s)", settings.app_name, settings.app_version, settings.app_env)
    db_ok, _ = check_postgres_connection()
    if db_ok:
        logger.info("PostgreSQL connection verified.")
        db = SessionLocal()
        try:
            recovered = recover_stale_pipelines(db, settings=settings, force_all_active=True)
            if recovered:
                logger.warning("Recovered %d stale interrupted pipeline job(s) on startup.", recovered)
        except Exception as exc:
            logger.warning("Skipped startup stale-pipeline check (%s).", type(exc).__name__)
        finally:
            db.close()
    else:
        logger.warning("PostgreSQL is unavailable at startup; health checks will report unhealthy.")

    await redis_manager.init(settings)
    try:
        yield
    finally:
        await redis_manager.close()
        engine.dispose()
        logger.info("Shutdown complete: PostgreSQL pool disposed and Redis closed.")


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application instance."""
    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "AI-Powered Intellectual Property Research Assistant. "
            "Preliminary research aid only — not legal advice."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=[
            "Retry-After",
            "X-RateLimit-Limit",
            "X-RateLimit-Remaining",
            "X-RateLimit-Reset",
        ],
    )

    register_exception_handlers(application)

    # Root and unversioned health endpoint
    application.include_router(health_router)
    # Versioned /api/v1 endpoints
    application.include_router(health_router, prefix=settings.api_v1_prefix)
    application.include_router(auth_router, prefix=settings.api_v1_prefix)
    application.include_router(users_router, prefix=settings.api_v1_prefix)
    application.include_router(inventions_router, prefix=settings.api_v1_prefix)
    application.include_router(documents_router, prefix=settings.api_v1_prefix)
    application.include_router(analyses_router, prefix=settings.api_v1_prefix)
    application.include_router(discovery_router, prefix=settings.api_v1_prefix)
    application.include_router(comparisons_router, prefix=settings.api_v1_prefix)
    application.include_router(reports_router, prefix=settings.api_v1_prefix)
    application.include_router(admin_router, prefix=settings.api_v1_prefix)
    application.include_router(learning_router, prefix=settings.api_v1_prefix)
    application.include_router(support_router, prefix=settings.api_v1_prefix)

    @application.get("/", response_model=RootResponse, tags=["Root"])
    async def root() -> RootResponse:
        return RootResponse(
            name=settings.app_name,
            version=settings.app_version,
            environment=settings.app_env,
            status="running",
            docs_url="/docs",
            health_url=f"{settings.api_v1_prefix}/health",
        )

    return application


app = create_app()
