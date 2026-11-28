"""M8.1 Administration endpoints protected strictly by admin RBAC."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.database import get_db
from app.models.user import User
from app.schemas.admin import (
    AdminActivityListResponse,
    AdminDashboardResponse,
    AdminDataSourceHealthCheckResponse,
    AdminDataSourceItem,
    AdminDataSourceListResponse,
    AdminSystemLogDetail,
    AdminSystemLogListResponse,
    AdminUpdateDataSourceRequest,
    AdminUpdateRoleRequest,
    AdminUpdateStatusRequest,
    AdminUserDetailResponse,
    AdminUserListResponse,
    AdminUserSummary,
    SystemLogLevelLiteral,
    UserRoleLiteral,
)
from app.services import admin_data_sources_service, admin_logs_service, admin_service

router = APIRouter(prefix="/admin", tags=["Administration"])


@router.get(
    "/dashboard",
    response_model=AdminDashboardResponse,
    status_code=status.HTTP_200_OK,
    summary="Get real database statistics, system health, and recent admin activity",
)
async def get_dashboard(
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> AdminDashboardResponse:
    return await admin_service.get_admin_dashboard(db=db)


@router.get(
    "/users",
    response_model=AdminUserListResponse,
    status_code=status.HTTP_200_OK,
    summary="List registered users with search, role/status filters, and activity counts",
)
async def list_users(
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
    q: Annotated[str | None, Query(max_length=120)] = None,
    role: Annotated[UserRoleLiteral | None, Query()] = None,
    is_active: Annotated[bool | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AdminUserListResponse:
    return admin_service.list_users_for_admin(
        db=db, q=q, role=role, is_active=is_active, limit=limit, offset=offset
    )


@router.get(
    "/users/{user_id}",
    response_model=AdminUserDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="View safe details and activity statistics for one user account",
)
async def get_user_detail(
    user_id: uuid.UUID,
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> AdminUserDetailResponse:
    return admin_service.get_user_detail_for_admin(db=db, user_id=user_id)


@router.patch(
    "/users/{user_id}/role",
    response_model=AdminUserSummary,
    status_code=status.HTTP_200_OK,
    summary="Update another user's role (blocks self-change and last-admin demotion)",
)
async def change_user_role(
    user_id: uuid.UUID,
    payload: AdminUpdateRoleRequest,
    admin_user: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> AdminUserSummary:
    return admin_service.update_user_role(
        db=db, actor=admin_user, target_user_id=user_id, payload=payload
    )


@router.patch(
    "/users/{user_id}/status",
    response_model=AdminUserSummary,
    status_code=status.HTTP_200_OK,
    summary="Activate or deactivate another user account (protects last active admin)",
)
async def change_user_status(
    user_id: uuid.UUID,
    payload: AdminUpdateStatusRequest,
    admin_user: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> AdminUserSummary:
    return admin_service.update_user_status(
        db=db, actor=admin_user, target_user_id=user_id, payload=payload
    )


@router.get(
    "/activity",
    response_model=AdminActivityListResponse,
    status_code=status.HTTP_200_OK,
    summary="List paginated administrative audit log entries",
)
async def list_activity_logs(
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
    action: Annotated[str | None, Query(max_length=80)] = None,
    target_type: Annotated[str | None, Query(max_length=40)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AdminActivityListResponse:
    return admin_service.list_admin_activity(
        db=db, action=action, target_type=target_type, limit=limit, offset=offset
    )


@router.get(
    "/data-sources",
    response_model=AdminDataSourceListResponse,
    status_code=status.HTTP_200_OK,
    summary="List configured research & patent data sources without exposing credentials",
)
async def list_data_sources(
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> AdminDataSourceListResponse:
    return admin_data_sources_service.list_data_sources_for_admin(db=db)


@router.get(
    "/data-sources/{source_id}",
    response_model=AdminDataSourceItem,
    status_code=status.HTTP_200_OK,
    summary="Retrieve details and health status for one configured data source",
)
async def get_data_source(
    source_id: uuid.UUID,
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> AdminDataSourceItem:
    return admin_data_sources_service.get_data_source_for_admin(
        db=db, source_id=source_id
    )


@router.patch(
    "/data-sources/{source_id}",
    response_model=AdminDataSourceItem,
    status_code=status.HTTP_200_OK,
    summary="Update editable governance settings (enabled status, display name, max results, timeout)",
)
async def update_data_source(
    source_id: uuid.UUID,
    payload: AdminUpdateDataSourceRequest,
    admin_user: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> AdminDataSourceItem:
    return admin_data_sources_service.update_data_source_for_admin(
        db=db, actor=admin_user, source_id=source_id, payload=payload
    )


@router.post(
    "/data-sources/{source_id}/health-check",
    response_model=AdminDataSourceHealthCheckResponse,
    status_code=status.HTTP_200_OK,
    summary="Safely test provider connectivity using predefined allowlisted endpoints",
)
async def check_data_source_health(
    source_id: uuid.UUID,
    admin_user: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> AdminDataSourceHealthCheckResponse:
    return await admin_data_sources_service.run_data_source_health_check(
        db=db, actor=admin_user, source_id=source_id
    )


@router.get(
    "/system-logs",
    response_model=AdminSystemLogListResponse,
    status_code=status.HTTP_200_OK,
    summary="List paginated and sanitized operational system logs with search & filters",
)
async def list_system_logs(
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
    level: Annotated[SystemLogLevelLiteral | None, Query()] = None,
    module: Annotated[str | None, Query(max_length=60)] = None,
    q: Annotated[str | None, Query(max_length=120)] = None,
    start_date: Annotated[datetime | None, Query()] = None,
    end_date: Annotated[datetime | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0, le=10000)] = 0,
) -> AdminSystemLogListResponse:
    return admin_logs_service.list_system_logs_for_admin(
        db=db,
        level=level,
        module=module,
        q=q,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/system-logs/{log_id}",
    response_model=AdminSystemLogDetail,
    status_code=status.HTTP_200_OK,
    summary="Retrieve full sanitized operational system log entry and metadata",
)
async def get_system_log_detail(
    log_id: uuid.UUID,
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> AdminSystemLogDetail:
    return admin_logs_service.get_system_log_detail_for_admin(db=db, log_id=log_id)
