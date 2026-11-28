"""M8.1 Administration service: real DB dashboard stats, user management, RBAC guards, and audit logs."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone

from fastapi import status
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.database import check_postgres_connection
from app.core.exceptions import AppException
from app.core.redis import redis_manager
from app.models.analysis import Analysis, Comparison, Report
from app.models.invention import Invention
from app.models.m8 import AdminActivityLog, SupportTicket
from app.models.system import InventionSearchRun, SystemLog
from app.models.user import RefreshToken, User
from app.schemas.admin import (
    AdminActivityListResponse,
    AdminActivityLogItem,
    AdminDashboardResponse,
    AdminDashboardStats,
    AdminSystemHealth,
    AdminUpdateRoleRequest,
    AdminUpdateStatusRequest,
    AdminUserActivityCounts,
    AdminUserDetailResponse,
    AdminUserListResponse,
    AdminUserSummary,
)

logger = logging.getLogger(__name__)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _activity_to_item(row: AdminActivityLog) -> AdminActivityLogItem:
    return AdminActivityLogItem(
        activity_id=row.activity_id,
        actor_user_id=row.actor_user_id,
        actor_name=row.actor.name if row.actor else None,
        actor_email=row.actor.email if row.actor else None,
        action=row.action,
        target_type=row.target_type,
        target_id=row.target_id,
        summary=row.summary,
        details_json=row.details_json,
        created_at=row.created_at,
    )


def record_admin_activity(
    db: Session,
    *,
    actor: User,
    action: str,
    target_type: str,
    target_id: str,
    summary: str,
    details_json: dict | None = None,
) -> AdminActivityLog:
    """Record a non-sensitive administrative audit entry and link the actor."""
    entry = AdminActivityLog(
        actor_user_id=actor.user_id,
        action=action,
        target_type=target_type,
        target_id=str(target_id),
        summary=summary,
        details_json=details_json,
    )
    entry.actor = actor
    db.add(entry)
    db.add(
        SystemLog(
            user_id=actor.user_id,
            level="INFO",
            module="admin",
            message=f"{action} on {target_type}:{target_id} — {summary}",
        )
    )
    return entry


def _scalar_count(db: Session, stmt) -> int:
    val = db.execute(stmt).scalar_one_or_none()
    return int(val or 0)


async def get_admin_dashboard(db: Session) -> AdminDashboardResponse:
    """Compute live database counts, dependency health, and recent admin activity."""
    stats = AdminDashboardStats(
        total_users=_scalar_count(db, select(func.count(User.user_id))),
        active_users=_scalar_count(
            db, select(func.count(User.user_id)).where(User.is_active.is_(True))
        ),
        admin_users=_scalar_count(
            db,
            select(func.count(User.user_id)).where(
                User.role == "admin", User.is_active.is_(True)
            ),
        ),
        total_inventions=_scalar_count(db, select(func.count(Invention.invention_id))),
        total_analyses=_scalar_count(db, select(func.count(Analysis.analysis_id))),
        total_prior_art_searches=_scalar_count(
            db, select(func.count(InventionSearchRun.search_run_id))
        ),
        total_comparisons=_scalar_count(
            db, select(func.count(Comparison.comparison_id))
        ),
        total_reports=_scalar_count(db, select(func.count(Report.report_id))),
        open_support_tickets=_scalar_count(
            db,
            select(func.count(SupportTicket.ticket_id)).where(
                SupportTicket.status == "Open"
            ),
        ),
        in_progress_support_tickets=_scalar_count(
            db,
            select(func.count(SupportTicket.ticket_id)).where(
                SupportTicket.status.in_(["In Progress", "Waiting for User"])
            ),
        ),
    )

    pg_ok, pg_state = check_postgres_connection()
    redis_ok, redis_state = await redis_manager.ping()
    cfg = get_settings()
    health = AdminSystemHealth(
        postgres_status="healthy" if pg_ok else f"unavailable ({pg_state})",
        redis_status="healthy" if redis_ok else f"unavailable ({redis_state})",
        rate_limit_backend=cfg.rate_limit_backend,
    )

    recent_rows = db.execute(
        select(AdminActivityLog)
        .options(selectinload(AdminActivityLog.actor))
        .order_by(AdminActivityLog.created_at.desc())
        .limit(12)
    ).scalars().all()

    return AdminDashboardResponse(
        stats=stats,
        system_health=health,
        recent_activity=[_activity_to_item(r) for r in recent_rows],
    )


def _load_user_activity_counts(db: Session, user_id: uuid.UUID) -> AdminUserActivityCounts:
    inv_count = _scalar_count(
        db,
        select(func.count(Invention.invention_id)).where(Invention.user_id == user_id),
    )
    analysis_count = _scalar_count(
        db,
        select(func.count(Analysis.analysis_id))
        .join(Invention, Analysis.invention_id == Invention.invention_id)
        .where(Invention.user_id == user_id),
    )
    search_count = _scalar_count(
        db,
        select(func.count(InventionSearchRun.search_run_id))
        .join(Invention, InventionSearchRun.invention_id == Invention.invention_id)
        .where(Invention.user_id == user_id),
    )
    report_count = _scalar_count(
        db,
        select(func.count(Report.report_id)).where(Report.user_id == user_id),
    )
    ticket_count = _scalar_count(
        db,
        select(func.count(SupportTicket.ticket_id)).where(SupportTicket.user_id == user_id),
    )
    return AdminUserActivityCounts(
        invention_count=inv_count,
        analysis_count=analysis_count,
        search_run_count=search_count,
        report_count=report_count,
        support_ticket_count=ticket_count,
    )


def _to_admin_user_summary(
    user: User, counts: AdminUserActivityCounts
) -> AdminUserSummary:
    return AdminUserSummary(
        user_id=user.user_id,
        name=user.name,
        email=user.email,
        role=user.role,  # type: ignore[arg-type]
        user_category=user.user_category,
        organization=user.organization,
        is_active=bool(user.is_active),
        created_at=user.created_at,
        updated_at=user.updated_at,
        activity=counts,
    )


def list_users_for_admin(
    db: Session,
    *,
    q: str | None = None,
    role: str | None = None,
    is_active: bool | None = None,
    limit: int = 25,
    offset: int = 0,
) -> AdminUserListResponse:
    """List users with optional search, role/status filtering, and activity counts."""
    stmt = select(User)
    count_stmt = select(func.count(User.user_id))

    if q and q.strip():
        pattern = f"%{q.strip()}%"
        cond = or_(User.name.ilike(pattern), User.email.ilike(pattern))
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)
    if role:
        stmt = stmt.where(User.role == role)
        count_stmt = count_stmt.where(User.role == role)
    if is_active is not None:
        stmt = stmt.where(User.is_active.is_(is_active))
        count_stmt = count_stmt.where(User.is_active.is_(is_active))

    total = _scalar_count(db, count_stmt)
    users = db.execute(
        stmt.order_by(User.created_at.desc()).offset(offset).limit(limit)
    ).scalars().all()

    items = [
        _to_admin_user_summary(u, _load_user_activity_counts(db, u.user_id))
        for u in users
    ]
    return AdminUserListResponse(items=items, total=total, limit=limit, offset=offset)


def get_user_detail_for_admin(
    db: Session, user_id: uuid.UUID
) -> AdminUserDetailResponse:
    """Fetch detailed user record, activity stats, and recent admin actions on that account."""
    user = db.execute(select(User).where(User.user_id == user_id)).scalar_one_or_none()
    if user is None:
        raise AppException(
            code="USER_NOT_FOUND",
            message="User account not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    counts = _load_user_activity_counts(db, user.user_id)
    recent_actions = db.execute(
        select(AdminActivityLog)
        .options(selectinload(AdminActivityLog.actor))
        .where(
            AdminActivityLog.target_type == "user",
            AdminActivityLog.target_id == str(user.user_id),
        )
        .order_by(AdminActivityLog.created_at.desc())
        .limit(10)
    ).scalars().all()

    summary = _to_admin_user_summary(user, counts)
    return AdminUserDetailResponse(
        **summary.model_dump(),
        recent_admin_actions=[_activity_to_item(a) for a in recent_actions],
    )


def _count_other_active_admins(db: Session, excluding_user_id: uuid.UUID) -> int:
    return _scalar_count(
        db,
        select(func.count(User.user_id)).where(
            User.role == "admin",
            User.is_active.is_(True),
            User.user_id != excluding_user_id,
        ),
    )


def update_user_role(
    db: Session,
    *,
    actor: User,
    target_user_id: uuid.UUID,
    payload: AdminUpdateRoleRequest,
) -> AdminUserSummary:
    """Change another user's role while blocking self-modification and last-admin demotion."""
    if actor.user_id == target_user_id:
        raise AppException(
            code="ADMIN_SELF_ACTION",
            message="Administrators cannot change their own role.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    target = db.execute(
        select(User).where(User.user_id == target_user_id)
    ).scalar_one_or_none()
    if target is None:
        raise AppException(
            code="USER_NOT_FOUND",
            message="Target user account not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    old_role = target.role
    if old_role == payload.role:
        return _to_admin_user_summary(
            target, _load_user_activity_counts(db, target.user_id)
        )

    if old_role == "admin" and payload.role != "admin" and target.is_active:
        if _count_other_active_admins(db, target.user_id) == 0:
            raise AppException(
                code="LAST_ADMIN_PROTECTED",
                message="Cannot demote the last active administrator.",
                status_code=status.HTTP_409_CONFLICT,
            )

    target.role = payload.role
    db.add(target)

    # Revoke active refresh sessions so privilege change takes effect safely
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == target.user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=_utcnow())
    )

    record_admin_activity(
        db,
        actor=actor,
        action="user_role_changed",
        target_type="user",
        target_id=str(target.user_id),
        summary=f"Changed role for {target.email} from '{old_role}' to '{payload.role}'.",
        details_json={"old_role": old_role, "new_role": payload.role},
    )
    db.commit()
    db.refresh(target)
    return _to_admin_user_summary(target, _load_user_activity_counts(db, target.user_id))


def update_user_status(
    db: Session,
    *,
    actor: User,
    target_user_id: uuid.UUID,
    payload: AdminUpdateStatusRequest,
) -> AdminUserSummary:
    """Activate or deactivate another user account, protecting the last active admin."""
    if actor.user_id == target_user_id:
        raise AppException(
            code="ADMIN_SELF_ACTION",
            message="Administrators cannot deactivate or alter their own active status.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    target = db.execute(
        select(User).where(User.user_id == target_user_id)
    ).scalar_one_or_none()
    if target is None:
        raise AppException(
            code="USER_NOT_FOUND",
            message="Target user account not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    old_status = bool(target.is_active)
    if old_status == payload.is_active:
        return _to_admin_user_summary(
            target, _load_user_activity_counts(db, target.user_id)
        )

    if old_status and not payload.is_active and target.role == "admin":
        if _count_other_active_admins(db, target.user_id) == 0:
            raise AppException(
                code="LAST_ADMIN_PROTECTED",
                message="Cannot deactivate the last active administrator.",
                status_code=status.HTTP_409_CONFLICT,
            )

    target.is_active = payload.is_active
    db.add(target)

    if not payload.is_active:
        db.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == target.user_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=_utcnow())
        )

    verb = "activated" if payload.is_active else "deactivated"
    record_admin_activity(
        db,
        actor=actor,
        action="user_status_changed",
        target_type="user",
        target_id=str(target.user_id),
        summary=f"Account {verb} for {target.email}.",
        details_json={
            "old_is_active": old_status,
            "new_is_active": payload.is_active,
            "reason": payload.reason,
        },
    )
    db.commit()
    db.refresh(target)
    return _to_admin_user_summary(target, _load_user_activity_counts(db, target.user_id))


def list_admin_activity(
    db: Session,
    *,
    action: str | None = None,
    target_type: str | None = None,
    limit: int = 30,
    offset: int = 0,
) -> AdminActivityListResponse:
    """Return paginated administrative audit logs newest-first."""
    stmt = select(AdminActivityLog).options(selectinload(AdminActivityLog.actor))
    count_stmt = select(func.count(AdminActivityLog.activity_id))

    if action and action.strip():
        stmt = stmt.where(AdminActivityLog.action == action.strip())
        count_stmt = count_stmt.where(AdminActivityLog.action == action.strip())
    if target_type and target_type.strip():
        stmt = stmt.where(AdminActivityLog.target_type == target_type.strip())
        count_stmt = count_stmt.where(AdminActivityLog.target_type == target_type.strip())

    total = _scalar_count(db, count_stmt)
    rows = db.execute(
        stmt.order_by(AdminActivityLog.created_at.desc()).offset(offset).limit(limit)
    ).scalars().all()

    return AdminActivityListResponse(
        items=[_activity_to_item(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )
