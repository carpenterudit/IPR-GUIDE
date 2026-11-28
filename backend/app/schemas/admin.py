"""Pydantic v2 schemas for M8.1 Administration dashboard, user management, and activity logs."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

UserRoleLiteral = Literal["user", "admin"]


class AdminSystemHealth(BaseModel):
    """Live dependency health status displayed on the admin dashboard."""

    postgres_status: str
    redis_status: str
    rate_limit_backend: str


class AdminDashboardStats(BaseModel):
    """Real database-backed platform statistics."""

    total_users: int
    active_users: int
    admin_users: int
    total_inventions: int
    total_analyses: int
    total_prior_art_searches: int
    total_comparisons: int
    total_reports: int
    open_support_tickets: int
    in_progress_support_tickets: int


class AdminActivityLogItem(BaseModel):
    """Single administrative audit log entry (never exposes secrets)."""

    model_config = ConfigDict(from_attributes=True)

    activity_id: uuid.UUID
    actor_user_id: uuid.UUID | None = None
    actor_name: str | None = None
    actor_email: str | None = None
    action: str
    target_type: str
    target_id: str
    summary: str
    details_json: dict[str, Any] | None = None
    created_at: datetime


class AdminDashboardResponse(BaseModel):
    """Complete admin dashboard overview payload."""

    stats: AdminDashboardStats
    system_health: AdminSystemHealth
    recent_activity: list[AdminActivityLogItem] = Field(default_factory=list)


class AdminUserActivityCounts(BaseModel):
    """Per-user database activity counts."""

    invention_count: int = 0
    analysis_count: int = 0
    search_run_count: int = 0
    report_count: int = 0
    support_ticket_count: int = 0


class AdminUserSummary(BaseModel):
    """Safe user record returned to administrators (never exposes password/token secrets)."""

    model_config = ConfigDict(from_attributes=True)

    user_id: uuid.UUID
    name: str
    email: str
    role: UserRoleLiteral
    user_category: str
    organization: str | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime
    activity: AdminUserActivityCounts = Field(default_factory=AdminUserActivityCounts)


class AdminUserListResponse(BaseModel):
    """Paginated user management list."""

    items: list[AdminUserSummary] = Field(default_factory=list)
    total: int
    limit: int
    offset: int


class AdminUserDetailResponse(AdminUserSummary):
    """Detailed user record plus recent administrative actions touching this account."""

    recent_admin_actions: list[AdminActivityLogItem] = Field(default_factory=list)


class AdminUpdateRoleRequest(BaseModel):
    """Request body for updating a user's RBAC role."""

    role: UserRoleLiteral


class AdminUpdateStatusRequest(BaseModel):
    """Request body for activating or deactivating a user account."""

    is_active: bool
    reason: str | None = Field(default=None, max_length=300)


class AdminActivityListResponse(BaseModel):
    """Paginated administrative audit log response."""

    items: list[AdminActivityLogItem] = Field(default_factory=list)
    total: int
    limit: int
    offset: int


DataSourceHealthStatusLiteral = Literal[
    "healthy",
    "degraded",
    "unavailable",
    "disabled",
    "not_configured",
]

SystemLogLevelLiteral = Literal["INFO", "WARNING", "ERROR"]


class AdminDataSourceItem(BaseModel):
    """Safe data-source governance record (never exposes raw API keys)."""

    model_config = ConfigDict(from_attributes=True)

    source_config_id: uuid.UUID
    provider_key: str
    display_name: str
    source_type: str
    is_enabled: bool
    requires_api_key: bool
    api_key_configured: bool
    api_key_env_var: str | None = None
    max_results: int
    timeout_seconds: int
    endpoint_display: str
    last_health_status: str | None = None
    last_health_checked_at: datetime | None = None
    last_health_error: str | None = None
    runtime_config_note: str
    updated_at: datetime


class AdminDataSourceListResponse(BaseModel):
    """List of configured research & patent data sources."""

    items: list[AdminDataSourceItem] = Field(default_factory=list)
    total: int


class AdminUpdateDataSourceRequest(BaseModel):
    """Validated editable fields for a research provider (provider_key and base_url immutable)."""

    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, min_length=2, max_length=100)
    is_enabled: bool | None = None
    max_results: int | None = Field(default=None, ge=1, le=25)
    timeout_seconds: int | None = Field(default=None, ge=2, le=60)


class AdminDataSourceHealthCheckResponse(BaseModel):
    """Normalized non-blocking provider health-check response."""

    data_source: AdminDataSourceItem
    status: DataSourceHealthStatusLiteral
    summary: str
    duration_ms: int
    checked_at: datetime


class AdminSystemLogItem(BaseModel):
    """Sanitized operational system log summary (never exposes secrets or local paths)."""

    model_config = ConfigDict(from_attributes=True)

    log_id: uuid.UUID
    user_id: uuid.UUID | None = None
    level: str
    module: str
    message: str
    has_metadata: bool = False
    created_at: datetime


class AdminSystemLogDetail(AdminSystemLogItem):
    """Detailed sanitized operational system log record including scrubbed metadata."""

    metadata_json: dict[str, Any] | None = None


class AdminSystemLogListResponse(BaseModel):
    """Paginated operational system logs response."""

    items: list[AdminSystemLogItem] = Field(default_factory=list)
    total: int
    limit: int
    offset: int
    available_modules: list[str] = Field(default_factory=list)
