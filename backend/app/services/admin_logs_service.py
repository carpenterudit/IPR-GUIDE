"""M9.4.2 Admin Operational System Logs query, filtering, and sanitization service."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.core.logging import redact_sensitive_text, sanitize_log_metadata
from app.models.system import SystemLog
from app.schemas.admin import (
    AdminSystemLogDetail,
    AdminSystemLogItem,
    AdminSystemLogListResponse,
    SystemLogLevelLiteral,
)

_KNOWN_LOG_MODULES = (
    "admin",
    "ai_extraction",
    "auth",
    "comparison",
    "data_sources",
    "discovery",
    "documents",
    "inventions",
    "pipeline_orchestrator",
    "report",
)


def _normalize_dt(value: datetime | None, *, end_of_day: bool = False) -> datetime | None:
    if value is None:
        return None
    dt = value
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    if (
        end_of_day
        and dt.hour == 0
        and dt.minute == 0
        and dt.second == 0
        and dt.microsecond == 0
    ):
        dt = dt.replace(hour=23, minute=59, second=59, microsecond=999999)
    return dt


def _sanitize_message(raw: str | None) -> str:
    return redact_sensitive_text(raw or "").strip()


def _to_log_summary(row: SystemLog) -> AdminSystemLogItem:
    return AdminSystemLogItem(
        log_id=row.log_id,
        user_id=row.user_id,
        level=row.level,
        module=row.module,
        message=_sanitize_message(row.message),
        has_metadata=bool(row.metadata_json),
        created_at=row.created_at,
    )


def _to_log_detail(row: SystemLog) -> AdminSystemLogDetail:
    safe_meta = sanitize_log_metadata(row.metadata_json)
    return AdminSystemLogDetail(
        log_id=row.log_id,
        user_id=row.user_id,
        level=row.level,
        module=row.module,
        message=_sanitize_message(row.message),
        has_metadata=bool(safe_meta),
        created_at=row.created_at,
        metadata_json=safe_meta if isinstance(safe_meta, dict) else None,
    )


def list_system_logs_for_admin(
    db: Session,
    *,
    level: SystemLogLevelLiteral | None = None,
    module: str | None = None,
    q: str | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    limit: int = 25,
    offset: int = 0,
) -> AdminSystemLogListResponse:
    """List operational SystemLog entries newest-first with strict admin sanitization."""
    start_dt = _normalize_dt(start_date, end_of_day=False)
    end_dt = _normalize_dt(end_date, end_of_day=True)
    if start_dt is not None and end_dt is not None and start_dt > end_dt:
        raise AppException(
            code="INVALID_DATE_RANGE",
            message="Start date cannot be later than end date.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    stmt = select(SystemLog)
    count_stmt = select(func.count(SystemLog.log_id))

    if level:
        stmt = stmt.where(SystemLog.level == level)
        count_stmt = count_stmt.where(SystemLog.level == level)
    if module and module.strip():
        mod_clean = module.strip()
        stmt = stmt.where(SystemLog.module == mod_clean)
        count_stmt = count_stmt.where(SystemLog.module == mod_clean)
    if q and q.strip():
        needle = f"%{q.strip()}%"
        cond = or_(SystemLog.message.ilike(needle), SystemLog.module.ilike(needle))
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)
    if start_dt is not None:
        stmt = stmt.where(SystemLog.created_at >= start_dt)
        count_stmt = count_stmt.where(SystemLog.created_at >= start_dt)
    if end_dt is not None:
        stmt = stmt.where(SystemLog.created_at <= end_dt)
        count_stmt = count_stmt.where(SystemLog.created_at <= end_dt)

    total = int(db.execute(count_stmt).scalar_one_or_none() or 0)
    rows = list(
        db.execute(
            stmt.order_by(SystemLog.created_at.desc(), SystemLog.log_id.desc())
            .offset(offset)
            .limit(limit)
        )
        .scalars()
        .all()
    )

    observed_mods = {r.module for r in rows if r.module}
    available_modules = sorted(set(_KNOWN_LOG_MODULES) | observed_mods)

    return AdminSystemLogListResponse(
        items=[_to_log_summary(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
        available_modules=available_modules,
    )


def get_system_log_detail_for_admin(
    db: Session,
    log_id: uuid.UUID,
) -> AdminSystemLogDetail:
    """Return one operational SystemLog entry with strictly redacted message and metadata."""
    row = db.execute(
        select(SystemLog).where(SystemLog.log_id == log_id)
    ).scalar_one_or_none()
    if row is None:
        raise AppException(
            code="SYSTEM_LOG_NOT_FOUND",
            message="Operational system log entry not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return _to_log_detail(row)
