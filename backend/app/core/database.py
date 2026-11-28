"""PostgreSQL database engine, connection pooling, session factory, and health helper."""

from __future__ import annotations

import logging
from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    """Declarative base shared by all 16 SQLAlchemy 2.0 models."""


def create_postgres_engine(settings: Settings | None = None) -> Engine:
    """Create a pooled SQLAlchemy 2.0 engine configured strictly for PostgreSQL."""
    cfg = settings or get_settings()
    return create_engine(
        cfg.database_url,
        pool_size=cfg.db_pool_size,
        max_overflow=cfg.db_max_overflow,
        pool_timeout=cfg.db_pool_timeout,
        pool_recycle=cfg.db_pool_recycle,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 5},
        future=True,
    )


engine: Engine = create_postgres_engine()
SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
    class_=Session,
)


def get_db() -> Generator[Session, None, None]:
    """Yield a scoped database session and ensure clean closure."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_postgres_connection(target_engine: Engine | None = None) -> tuple[bool, str]:
    """Safely verify PostgreSQL connectivity without exposing credentials."""
    db_engine = target_engine or engine
    try:
        with db_engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True, "connected"
    except SQLAlchemyError as exc:
        logger.error("PostgreSQL connectivity check failed: %s", exc.__class__.__name__)
        return False, "unavailable"
    except Exception as exc:  # pragma: no cover - defensive guard
        logger.error("Unexpected database check error: %s", exc.__class__.__name__)
        return False, "unavailable"
