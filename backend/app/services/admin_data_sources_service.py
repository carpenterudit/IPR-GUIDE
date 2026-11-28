"""M9.4.1 Admin Data-Source Governance & Safe Provider Health Check service."""

from __future__ import annotations

import json
import logging
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import httpx
from fastapi import status
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.core.logging import redact_sensitive_text, sanitize_log_metadata
from app.models.system import DataSource, SystemLog
from app.models.user import User
from app.schemas.admin import (
    AdminDataSourceHealthCheckResponse,
    AdminDataSourceItem,
    AdminDataSourceListResponse,
    AdminUpdateDataSourceRequest,
    DataSourceHealthStatusLiteral,
)
from app.schemas.discovery import GeneratedQueriesPayload
from app.services.admin_service import record_admin_activity
from app.services.search.arxiv import ArxivSearchProvider
from app.services.search.base import BaseSearchProvider, ProviderSearchOutcome
from app.services.search.crossref import CrossrefSearchProvider
from app.services.search.demo_patents import DemoPatentCorpusProvider
from app.services.search.openalex import OpenAlexSearchProvider
from app.services.search.patentsview import PatentsViewSearchProvider

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class CanonicalProviderSpec:
    """Immutable allowlisted definition for each built-in search/research provider."""

    provider_key: str
    default_display_name: str
    source_type: str
    requires_api_key: bool
    api_key_env_var: str | None
    canonical_base_url: str | None
    enable_setting_attr: str
    default_timeout_seconds: int
    sort_order: int


CANONICAL_DATA_SOURCES: dict[str, CanonicalProviderSpec] = {
    "openalex": CanonicalProviderSpec(
        provider_key="openalex",
        default_display_name="OpenAlex",
        source_type="research_paper",
        requires_api_key=False,
        api_key_env_var=None,
        canonical_base_url="https://api.openalex.org/works",
        enable_setting_attr="enable_openalex",
        default_timeout_seconds=12,
        sort_order=1,
    ),
    "crossref": CanonicalProviderSpec(
        provider_key="crossref",
        default_display_name="Crossref",
        source_type="research_paper",
        requires_api_key=False,
        api_key_env_var=None,
        canonical_base_url="https://api.crossref.org/works",
        enable_setting_attr="enable_crossref",
        default_timeout_seconds=12,
        sort_order=2,
    ),
    "arxiv": CanonicalProviderSpec(
        provider_key="arxiv",
        default_display_name="arXiv",
        source_type="preprint",
        requires_api_key=False,
        api_key_env_var=None,
        canonical_base_url="https://export.arxiv.org/api/query",
        enable_setting_attr="enable_arxiv",
        default_timeout_seconds=12,
        sort_order=3,
    ),
    "patentsview": CanonicalProviderSpec(
        provider_key="patentsview",
        default_display_name="USPTO PatentsView",
        source_type="patent",
        requires_api_key=True,
        api_key_env_var="PATENTSVIEW_API_KEY",
        canonical_base_url="https://search.patentsview.org/api/v1/patent/",
        enable_setting_attr="enable_patentsview",
        default_timeout_seconds=12,
        sort_order=4,
    ),
    "demo_patent_corpus": CanonicalProviderSpec(
        provider_key="demo_patent_corpus",
        default_display_name="Demo Patent Corpus",
        source_type="local_corpus",
        requires_api_key=False,
        api_key_env_var=None,
        canonical_base_url=None,
        enable_setting_attr="enable_demo_patent_corpus",
        default_timeout_seconds=5,
        sort_order=5,
    ),
}

_RUNTIME_CONFIG_NOTE = (
    "Enabled status, max results, and timeout govern runtime discovery and search requests. "
    "Provider keys, base URLs, and API credentials are locked to environment configuration."
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _is_api_key_configured(spec: CanonicalProviderSpec, settings: Settings) -> bool:
    if not spec.requires_api_key:
        return True
    if spec.provider_key == "patentsview":
        return bool(settings.patentsview_api_key.strip())
    return False


def _sanitize_health_error(raw: str | None) -> str | None:
    if not raw or not isinstance(raw, str):
        return None
    cleaned = redact_sensitive_text(raw).strip()
    return cleaned[:300] or None


def _to_admin_data_source_item(
    row: DataSource, settings: Settings
) -> AdminDataSourceItem:
    spec = CANONICAL_DATA_SOURCES.get(row.provider_key)
    requires_key = spec.requires_api_key if spec else bool(row.requires_api_key)
    api_key_configured = (
        _is_api_key_configured(spec, settings) if spec else (not requires_key)
    )
    endpoint_display = (
        spec.canonical_base_url or "Local file corpus (demo_patents.json)"
        if spec
        else (row.base_url or "Predefined endpoint")
    )
    return AdminDataSourceItem(
        source_config_id=row.source_config_id,
        provider_key=row.provider_key,
        display_name=row.display_name,
        source_type=spec.source_type if spec else row.source_type,
        is_enabled=bool(row.is_enabled),
        requires_api_key=requires_key,
        api_key_configured=api_key_configured,
        api_key_env_var=spec.api_key_env_var if spec else None,
        max_results=int(row.max_results),
        timeout_seconds=int(row.timeout_seconds),
        endpoint_display=endpoint_display,
        last_health_status=row.last_health_status,
        last_health_checked_at=row.last_health_checked_at,
        last_health_error=_sanitize_health_error(row.last_health_error),
        runtime_config_note=_RUNTIME_CONFIG_NOTE,
        updated_at=row.updated_at,
    )


def ensure_default_data_sources(
    db: Session, settings: Settings | None = None
) -> list[DataSource]:
    """Idempotently bootstrap canonical DataSource rows if missing."""
    cfg = settings or get_settings()
    existing = list(db.execute(select(DataSource)).scalars().all())
    by_key = {row.provider_key: row for row in existing}
    now = _utcnow()
    inserted = False

    for key, spec in CANONICAL_DATA_SOURCES.items():
        if key in by_key:
            continue
        env_enabled = bool(getattr(cfg, spec.enable_setting_attr, True))
        env_max_results = min(25, max(1, int(cfg.search_max_results_per_provider)))
        env_timeout = (
            spec.default_timeout_seconds
            if key == "demo_patent_corpus"
            else min(60, max(2, int(round(cfg.search_timeout_seconds))))
        )
        initial_health: str | None = None
        if not env_enabled:
            initial_health = "disabled"
        elif spec.requires_api_key and not _is_api_key_configured(spec, cfg):
            initial_health = "not_configured"

        row = DataSource(
            provider_key=spec.provider_key,
            display_name=spec.default_display_name,
            source_type=spec.source_type,
            is_enabled=env_enabled,
            requires_api_key=spec.requires_api_key,
            max_results=env_max_results,
            timeout_seconds=env_timeout,
            base_url=spec.canonical_base_url,
            last_health_status=initial_health,
            last_health_checked_at=None,
            last_health_error=None,
            updated_at=now,
        )
        db.add(row)
        by_key[key] = row
        inserted = True

    if inserted:
        db.commit()

    ordered = [
        by_key[k]
        for k in sorted(
            by_key.keys(),
            key=lambda pk: (
                CANONICAL_DATA_SOURCES[pk].sort_order
                if pk in CANONICAL_DATA_SOURCES
                else 99,
                pk,
            ),
        )
        if k in CANONICAL_DATA_SOURCES
    ]
    return ordered


def resolve_provider_runtime_configs(
    db: Session | None,
    base_settings: Settings,
) -> tuple[dict[str, Settings], dict[str, uuid.UUID]]:
    """Load DB DataSource overrides safely when available without failing minimal unit mocks."""
    if db is None:
        return {}, {}
    try:
        res = db.execute(select(DataSource))
        scalars_fn = getattr(res, "scalars", None)
        if not callable(scalars_fn):
            return {}, {}
        rows = list(scalars_fn().all())
    except SQLAlchemyError as exc:
        logger.warning(
            "Unable to load DataSource runtime overrides (%s); falling back to env settings.",
            exc.__class__.__name__,
        )
        return {}, {}

    if not rows:
        return {}, {}

    per_provider_settings: dict[str, Settings] = {}
    config_ids: dict[str, uuid.UUID] = {}
    for row in rows:
        spec = CANONICAL_DATA_SOURCES.get(row.provider_key)
        if spec is None:
            continue
        config_ids[row.provider_key] = row.source_config_id
        effective_enabled = bool(row.is_enabled)
        if spec.requires_api_key and not _is_api_key_configured(spec, base_settings):
            effective_enabled = False
        per_provider_settings[row.provider_key] = base_settings.model_copy(
            update={
                spec.enable_setting_attr: effective_enabled,
                "search_max_results_per_provider": min(25, max(1, int(row.max_results))),
                "search_timeout_seconds": float(
                    min(60, max(2, int(row.timeout_seconds)))
                ),
            }
        )
    return per_provider_settings, config_ids


def list_data_sources_for_admin(
    db: Session,
    settings: Settings | None = None,
) -> AdminDataSourceListResponse:
    """List all canonical research & patent data sources for administrators."""
    cfg = settings or get_settings()
    rows = ensure_default_data_sources(db, settings=cfg)
    items = [_to_admin_data_source_item(row, cfg) for row in rows]
    return AdminDataSourceListResponse(items=items, total=len(items))


def get_data_source_for_admin(
    db: Session,
    source_id: uuid.UUID,
    settings: Settings | None = None,
) -> AdminDataSourceItem:
    """Fetch a single canonical data-source configuration by ID."""
    cfg = settings or get_settings()
    ensure_default_data_sources(db, settings=cfg)
    row = db.execute(
        select(DataSource).where(DataSource.source_config_id == source_id)
    ).scalar_one_or_none()
    if row is None or row.provider_key not in CANONICAL_DATA_SOURCES:
        raise AppException(
            code="DATA_SOURCE_NOT_FOUND",
            message="Configured data source not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return _to_admin_data_source_item(row, cfg)


def update_data_source_for_admin(
    db: Session,
    *,
    actor: User,
    source_id: uuid.UUID,
    payload: AdminUpdateDataSourceRequest,
    settings: Settings | None = None,
) -> AdminDataSourceItem:
    """Update validated governance parameters for a canonical provider and record audit logs."""
    cfg = settings or get_settings()
    ensure_default_data_sources(db, settings=cfg)
    row = db.execute(
        select(DataSource).where(DataSource.source_config_id == source_id)
    ).scalar_one_or_none()
    if row is None or row.provider_key not in CANONICAL_DATA_SOURCES:
        raise AppException(
            code="DATA_SOURCE_NOT_FOUND",
            message="Configured data source not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    if (
        payload.display_name is None
        and payload.is_enabled is None
        and payload.max_results is None
        and payload.timeout_seconds is None
    ):
        raise AppException(
            code="NO_FIELDS_PROVIDED",
            message="Provide at least one editable data-source field to update.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    changes: dict[str, dict[str, Any]] = {}

    if payload.display_name is not None:
        cleaned_name = " ".join(payload.display_name.split()).strip()
        if len(cleaned_name) < 2:
            raise AppException(
                code="INVALID_DISPLAY_NAME",
                message="Display name must contain at least 2 non-whitespace characters.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
        if cleaned_name != row.display_name:
            changes["display_name"] = {"old": row.display_name, "new": cleaned_name}
            row.display_name = cleaned_name

    if payload.max_results is not None and int(payload.max_results) != int(row.max_results):
        changes["max_results"] = {
            "old": int(row.max_results),
            "new": int(payload.max_results),
        }
        row.max_results = int(payload.max_results)

    if payload.timeout_seconds is not None and int(payload.timeout_seconds) != int(
        row.timeout_seconds
    ):
        changes["timeout_seconds"] = {
            "old": int(row.timeout_seconds),
            "new": int(payload.timeout_seconds),
        }
        row.timeout_seconds = int(payload.timeout_seconds)

    if payload.is_enabled is not None and bool(payload.is_enabled) != bool(row.is_enabled):
        old_enabled = bool(row.is_enabled)
        row.is_enabled = bool(payload.is_enabled)
        changes["is_enabled"] = {"old": old_enabled, "new": row.is_enabled}
        if not row.is_enabled:
            row.last_health_status = "disabled"
            row.last_health_error = None
        elif row.last_health_status == "disabled":
            # Never assume healthy merely upon enabling until a check or search confirms it.
            row.last_health_status = None
            row.last_health_error = None

    row.updated_at = _utcnow()
    db.add(row)

    summary = (
        f"Updated data source '{row.provider_key}' configuration."
        if changes
        else f"Submitted no-op update for data source '{row.provider_key}'."
    )
    safe_details = sanitize_log_metadata(
        {"provider_key": row.provider_key, "changes": changes}
    )
    record_admin_activity(
        db,
        actor=actor,
        action="data_source_updated",
        target_type="data_source",
        target_id=str(row.source_config_id),
        summary=summary,
        details_json=safe_details,
    )
    db.add(
        SystemLog(
            user_id=actor.user_id,
            level="INFO",
            module="data_sources",
            message=redact_sensitive_text(summary),
            metadata_json=safe_details,
        )
    )
    db.commit()
    db.refresh(row)
    return _to_admin_data_source_item(row, cfg)


def _build_health_probe_provider(
    provider_key: str,
    probe_settings: Settings,
    http_client: httpx.AsyncClient | None = None,
) -> BaseSearchProvider:
    if provider_key == "openalex":
        return OpenAlexSearchProvider(settings=probe_settings, http_client=http_client)
    if provider_key == "crossref":
        return CrossrefSearchProvider(settings=probe_settings, http_client=http_client)
    if provider_key == "arxiv":
        return ArxivSearchProvider(settings=probe_settings, http_client=http_client)
    if provider_key == "patentsview":
        return PatentsViewSearchProvider(settings=probe_settings, http_client=http_client)
    return DemoPatentCorpusProvider(settings=probe_settings)


async def run_data_source_health_check(
    db: Session,
    *,
    actor: User,
    source_id: uuid.UUID,
    settings: Settings | None = None,
    providers_override: dict[str, BaseSearchProvider] | None = None,
    http_client: httpx.AsyncClient | None = None,
) -> AdminDataSourceHealthCheckResponse:
    """Safely test a canonical provider's connectivity without SSRF or credential exposure."""
    cfg = settings or get_settings()
    ensure_default_data_sources(db, settings=cfg)
    row = db.execute(
        select(DataSource).where(DataSource.source_config_id == source_id)
    ).scalar_one_or_none()
    if row is None or row.provider_key not in CANONICAL_DATA_SOURCES:
        raise AppException(
            code="DATA_SOURCE_NOT_FOUND",
            message="Configured data source not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    spec = CANONICAL_DATA_SOURCES[row.provider_key]
    checked_at = _utcnow()
    started = time.perf_counter()

    normalized_status: DataSourceHealthStatusLiteral
    summary: str
    error_detail: str | None = None

    if not row.is_enabled:
        normalized_status = "disabled"
        summary = f"{row.display_name} is currently disabled."
    elif spec.requires_api_key and not _is_api_key_configured(spec, cfg):
        normalized_status = "not_configured"
        summary = (
            f"{row.display_name} requires {spec.api_key_env_var or 'an API key'}, "
            "which is not configured in environment variables."
        )
        error_detail = summary
    elif row.provider_key == "demo_patent_corpus" and (
        providers_override is None or row.provider_key not in providers_override
    ):
        provider = DemoPatentCorpusProvider(settings=cfg)
        try:
            raw_records = json.loads(provider.corpus_path.read_text(encoding="utf-8"))
            if isinstance(raw_records, list) and len(raw_records) > 0:
                normalized_status = "healthy"
                summary = f"Local Demo Patent Corpus loaded cleanly ({len(raw_records)} curated entries)."
            else:
                normalized_status = "unavailable"
                summary = "Local Demo Patent Corpus file is empty or malformed."
                error_detail = summary
        except Exception as exc:
            normalized_status = "unavailable"
            summary = f"Local Demo Patent Corpus could not be read ({exc.__class__.__name__})."
            error_detail = summary
    else:
        probe_timeout = float(min(15, max(2, int(row.timeout_seconds))))
        probe_settings = cfg.model_copy(
            update={
                spec.enable_setting_attr: True,
                "search_timeout_seconds": probe_timeout,
                "search_max_retries": 0,
            }
        )
        adapter = (
            providers_override[row.provider_key]
            if providers_override and row.provider_key in providers_override
            else _build_health_probe_provider(
                row.provider_key, probe_settings, http_client=http_client
            )
        )
        probe_query = GeneratedQueriesPayload(primary_query="sensor")
        try:
            outcome: ProviderSearchOutcome = await adapter.search(
                queries=probe_query,
                max_results=1,
            )
            if outcome.status in {"success", "empty"}:
                normalized_status = "healthy"
                summary = (
                    f"{row.display_name} responded cleanly "
                    f"(probe returned {len(outcome.results)} sample item(s))."
                )
            elif outcome.status == "rate_limited":
                normalized_status = "degraded"
                error_detail = _sanitize_health_error(outcome.error_detail) or (
                    f"{row.display_name} reported upstream rate limiting (HTTP 429)."
                )
                summary = error_detail
            elif outcome.status == "skipped":
                normalized_status = "not_configured"
                error_detail = _sanitize_health_error(outcome.error_detail) or (
                    f"{row.display_name} is not configured for live checks."
                )
                summary = error_detail
            else:
                normalized_status = "unavailable"
                error_detail = _sanitize_health_error(outcome.error_detail) or (
                    f"{row.display_name} probe ended with status '{outcome.status}'."
                )
                summary = error_detail
        except Exception as exc:
            normalized_status = "unavailable"
            error_detail = _sanitize_health_error(
                f"{row.display_name} connectivity check failed ({exc.__class__.__name__})."
            )
            summary = error_detail or f"{row.display_name} connectivity check failed."

    duration_ms = int((time.perf_counter() - started) * 1000)
    safe_error = _sanitize_health_error(error_detail)

    row.last_health_status = normalized_status
    row.last_health_checked_at = checked_at
    row.last_health_error = safe_error
    db.add(row)

    safe_meta = sanitize_log_metadata(
        {
            "provider_key": row.provider_key,
            "health_status": normalized_status,
            "duration_ms": duration_ms,
            "error_summary": safe_error,
        }
    )
    record_admin_activity(
        db,
        actor=actor,
        action="data_source_health_checked",
        target_type="data_source",
        target_id=str(row.source_config_id),
        summary=f"Health check for '{row.provider_key}' returned '{normalized_status}'.",
        details_json=safe_meta,
    )
    db.add(
        SystemLog(
            user_id=actor.user_id,
            level="INFO" if normalized_status in {"healthy", "disabled"} else "WARNING",
            module="data_sources",
            message=redact_sensitive_text(
                f"Provider '{row.provider_key}' health check: {normalized_status} ({summary})"
            ),
            metadata_json=safe_meta,
        )
    )
    db.commit()
    db.refresh(row)

    return AdminDataSourceHealthCheckResponse(
        data_source=_to_admin_data_source_item(row, cfg),
        status=normalized_status,
        summary=redact_sensitive_text(summary),
        duration_ms=duration_ms,
        checked_at=checked_at,
    )
