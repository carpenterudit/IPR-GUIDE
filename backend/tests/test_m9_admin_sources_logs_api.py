"""API, RBAC, sanitization, SSRF/validation, and provider health tests for M9.4."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.database import get_db
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.m8 import AdminActivityLog
from app.models.system import DataSource, SystemLog
from app.models.user import User
from app.services.search.arxiv import ArxivSearchProvider
from app.services.search.crossref import CrossrefSearchProvider
from app.services.search.openalex import OpenAlexSearchProvider
from app.services.search.patentsview import PatentsViewSearchProvider


class _FakeResult:
    def __init__(self, items: list[Any] | None = None, scalar: Any = None) -> None:
        self._items = items or []
        self._scalar = scalar

    def scalar_one_or_none(self) -> Any:
        return self._scalar

    def scalars(self) -> "_FakeResult":
        return self

    def all(self) -> list[Any]:
        return self._items


class _InMemoryM94Session:
    """Thread-safe unit-test double for M9.4 DataSource and SystemLog endpoints (NOT SQLite)."""

    def __init__(self) -> None:
        now = datetime.now(timezone.utc)
        self.admin = User(
            user_id=uuid.uuid4(),
            name="Admin M94",
            email="admin_m94@example.com",
            password_hash=hash_password("AdminPass123!"),
            role="admin",
            user_category="researcher",
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        self.user = User(
            user_id=uuid.uuid4(),
            name="Regular M94",
            email="user_m94@example.com",
            password_hash=hash_password("UserPass123!"),
            role="user",
            user_category="inventor",
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        self.users: dict[uuid.UUID, User] = {
            self.admin.user_id: self.admin,
            self.user.user_id: self.user,
        }
        self.data_sources: dict[uuid.UUID, DataSource] = {}
        self.system_logs: dict[uuid.UUID, SystemLog] = {}
        self.activity_logs: list[AdminActivityLog] = []
        self._pending: list[Any] = []

    def add(self, obj: Any) -> None:
        self._pending.append(obj)

    def flush(self) -> None:
        now = datetime.now(timezone.utc)
        for obj in list(self._pending):
            if isinstance(obj, DataSource):
                if obj.source_config_id is None:
                    obj.source_config_id = uuid.uuid4()
                if obj.updated_at is None:
                    obj.updated_at = now
                self.data_sources[obj.source_config_id] = obj
            elif isinstance(obj, AdminActivityLog):
                if obj.activity_id is None:
                    obj.activity_id = uuid.uuid4()
                if obj.created_at is None:
                    obj.created_at = now
                self.activity_logs.append(obj)
            elif isinstance(obj, SystemLog):
                if obj.log_id is None:
                    obj.log_id = uuid.uuid4()
                if obj.created_at is None:
                    obj.created_at = now
                self.system_logs[obj.log_id] = obj
        self._pending.clear()

    def commit(self) -> None:
        self.flush()

    def rollback(self) -> None:
        self._pending.clear()

    def refresh(self, _obj: Any) -> None:
        pass

    def close(self) -> None:
        pass

    def _filter_system_logs(self, sql_text: str, params: dict[str, Any]) -> list[SystemLog]:
        rows = list(self.system_logs.values())
        if "system_logs.level =" in sql_text:
            lvl = next((v for k, v in params.items() if k.startswith("level")), None)
            if lvl is not None:
                rows = [r for r in rows if r.level == lvl]
        if "system_logs.module =" in sql_text:
            mod = next((v for k, v in params.items() if k.startswith("module")), None)
            if mod is not None:
                rows = [r for r in rows if r.module == mod]
        q_val = next(
            (v for k, v in params.items() if k.startswith("message") or k.startswith("module_")),
            None,
        )
        # Match ilike search expression "(lower(system_logs.message) LIKE ... OR lower(system_logs.module) LIKE ...)"
        if "LIKE" in sql_text.upper():
            ilike_vals = [
                v for v in params.values() if isinstance(v, str) and v.startswith("%") and v.endswith("%")
            ]
            if ilike_vals:
                needle = ilike_vals[0].strip("%").lower()
                rows = [
                    r
                    for r in rows
                    if needle in r.message.lower() or needle in r.module.lower()
                ]
        if "system_logs.created_at >=" in sql_text:
            start_vals = [
                v
                for k, v in params.items()
                if k.startswith("created_at") and isinstance(v, datetime)
            ]
            if start_vals:
                start_dt = min(start_vals) if "system_logs.created_at <=" in sql_text and len(start_vals) > 1 else start_vals[0]
                rows = [r for r in rows if r.created_at >= start_dt]
        if "system_logs.created_at <=" in sql_text:
            dt_vals = [
                v
                for k, v in params.items()
                if k.startswith("created_at") and isinstance(v, datetime)
            ]
            if dt_vals:
                end_dt = max(dt_vals) if "system_logs.created_at >=" in sql_text and len(dt_vals) > 1 else dt_vals[0]
                rows = [r for r in rows if r.created_at <= end_dt]
        rows.sort(key=lambda r: (r.created_at, str(r.log_id)), reverse=True)
        return rows

    def execute(self, stmt: Any) -> _FakeResult:
        compiled = stmt.compile()
        params = compiled.params
        sql_text = str(compiled)

        if "FROM users" in sql_text:
            uid = next((v for k, v in params.items() if k.startswith("user_id")), None)
            return _FakeResult(scalar=self.users.get(uid))

        if "FROM data_sources" in sql_text:
            if "data_sources.source_config_id =" in sql_text:
                sid = next(
                    (v for k, v in params.items() if k.startswith("source_config_id")), None
                )
                return _FakeResult(scalar=self.data_sources.get(sid))
            rows = list(self.data_sources.values())
            return _FakeResult(items=rows)

        if "count(system_logs.log_id)" in sql_text:
            filtered = self._filter_system_logs(sql_text, params)
            return _FakeResult(scalar=len(filtered))

        if "FROM system_logs" in sql_text:
            if "system_logs.log_id =" in sql_text:
                lid = next((v for k, v in params.items() if k.startswith("log_id")), None)
                return _FakeResult(scalar=self.system_logs.get(lid))
            filtered = self._filter_system_logs(sql_text, params)
            offset_val = 0
            limit_val = len(filtered)
            for k, v in params.items():
                if k.startswith("param_"):
                    # SQLAlchemy binds LIMIT/OFFSET as integer params
                    pass
            # Read clause limit/offset directly if compiled onto statement
            if getattr(stmt, "_offset_clause", None) is not None and stmt._offset_clause.value is not None:
                offset_val = int(stmt._offset_clause.value)
            if getattr(stmt, "_limit_clause", None) is not None and stmt._limit_clause.value is not None:
                limit_val = int(stmt._limit_clause.value)
            return _FakeResult(items=filtered[offset_val : offset_val + limit_val])

        if "count(admin_activity_logs.activity_id)" in sql_text:
            return _FakeResult(scalar=len(self.activity_logs))

        if "FROM admin_activity_logs" in sql_text:
            rows = sorted(self.activity_logs, key=lambda r: r.created_at, reverse=True)
            return _FakeResult(items=rows)

        return _FakeResult()


def _headers(user: User) -> dict[str, str]:
    tok, _ = create_access_token(user.user_id, user.role)
    return {"Authorization": f"Bearer {tok}"}


def test_m9_data_sources_rbac_update_validation_ssrf_guard_and_runtime_disable() -> None:
    db = _InMemoryM94Session()
    admin_headers = _headers(db.admin)
    user_headers = _headers(db.user)

    test_cfg = Settings(
        patentsview_api_key="PV-ULTRA-SECRET-987654",
        enable_patentsview=False,
    )

    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)

        # 1. List bootstraps all 5 canonical providers and requires admin
        assert client.get("/api/v1/admin/data-sources").status_code == 401
        assert client.get("/api/v1/admin/data-sources", headers=user_headers).status_code == 403

        list_resp = client.get("/api/v1/admin/data-sources", headers=admin_headers)
        assert list_resp.status_code == 200
        body = list_resp.json()
        assert body["total"] == 5
        keys = [item["provider_key"] for item in body["items"]]
        assert set(keys) == {
            "openalex",
            "crossref",
            "arxiv",
            "patentsview",
            "demo_patent_corpus",
        }

        # Ensure raw API keys NEVER appear in response JSON
        with patch(
            "app.services.admin_data_sources_service.get_settings",
            return_value=test_cfg,
        ):
            masked_resp = client.get("/api/v1/admin/data-sources", headers=admin_headers)
            assert masked_resp.status_code == 200
            assert "PV-ULTRA-SECRET-987654" not in masked_resp.text
            pv_item = next(
                x for x in masked_resp.json()["items"] if x["provider_key"] == "patentsview"
            )
            assert pv_item["requires_api_key"] is True
            assert pv_item["api_key_configured"] is True

        openalex_id = next(
            item["source_config_id"]
            for item in body["items"]
            if item["provider_key"] == "openalex"
        )

        # Unauthenticated & non-admin forbidden on detail, update, health-check
        assert client.get(f"/api/v1/admin/data-sources/{openalex_id}").status_code == 401
        assert (
            client.get(
                f"/api/v1/admin/data-sources/{openalex_id}", headers=user_headers
            ).status_code
            == 403
        )
        assert (
            client.patch(
                f"/api/v1/admin/data-sources/{openalex_id}", json={"max_results": 5}
            ).status_code
            == 401
        )
        assert (
            client.patch(
                f"/api/v1/admin/data-sources/{openalex_id}",
                headers=user_headers,
                json={"max_results": 5},
            ).status_code
            == 403
        )
        assert (
            client.post(f"/api/v1/admin/data-sources/{openalex_id}/health-check").status_code
            == 401
        )
        assert (
            client.post(
                f"/api/v1/admin/data-sources/{openalex_id}/health-check", headers=user_headers
            ).status_code
            == 403
        )

        # 2. SSRF & schema guards block immutable keys, arbitrary URLs, and out-of-range caps
        assert (
            client.patch(
                f"/api/v1/admin/data-sources/{openalex_id}",
                headers=admin_headers,
                json={"base_url": "http://169.254.169.254/latest/meta-data"},
            ).status_code
            == 422
        )
        assert (
            client.patch(
                f"/api/v1/admin/data-sources/{openalex_id}",
                headers=admin_headers,
                json={"provider_key": "custom_evil"},
            ).status_code
            == 422
        )
        assert (
            client.patch(
                f"/api/v1/admin/data-sources/{openalex_id}",
                headers=admin_headers,
                json={"max_results": 999, "timeout_seconds": 1},
            ).status_code
            == 422
        )
        assert (
            client.patch(
                f"/api/v1/admin/data-sources/{openalex_id}",
                headers=admin_headers,
                json={},
            ).status_code
            == 422
        )

        # 3. Valid admin update disables OpenAlex + changes timeout & cap + writes Audit/SystemLog
        upd = client.patch(
            f"/api/v1/admin/data-sources/{openalex_id}",
            headers=admin_headers,
            json={
                "display_name": "OpenAlex Scholarly Works",
                "is_enabled": False,
                "max_results": 4,
                "timeout_seconds": 15,
            },
        )
        assert upd.status_code == 200
        upd_data = upd.json()
        assert upd_data["display_name"] == "OpenAlex Scholarly Works"
        assert upd_data["is_enabled"] is False
        assert upd_data["last_health_status"] == "disabled"
        assert upd_data["max_results"] == 4
        assert upd_data["timeout_seconds"] == 15

        assert any(a.action == "data_source_updated" for a in db.activity_logs)
        assert any(
            l.module == "data_sources" and "openalex" in l.message
            for l in db.system_logs.values()
        )

        # 4. Runtime standalone search honors DB disabled flag for OpenAlex!
        search_resp = client.get(
            "/api/v1/search?q=battery%20separator&providers=openalex,demo_patent_corpus",
            headers=user_headers,
        )
        assert search_resp.status_code == 200
        statuses = {p["provider_key"]: p for p in search_resp.json()["provider_statuses"]}
        assert statuses["openalex"]["status"] == "disabled"
        assert statuses["demo_patent_corpus"]["status"] in {"success", "empty"}

        # 404 on unknown UUID
        assert (
            client.get(
                f"/api/v1/admin/data-sources/{uuid.uuid4()}", headers=admin_headers
            ).status_code
            == 404
        )
    finally:
        app.dependency_overrides.clear()


def test_m9_data_sources_health_check_normalized_statuses_and_isolation() -> None:
    db = _InMemoryM94Session()
    admin_headers = _headers(db.admin)
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        list_resp = client.get("/api/v1/admin/data-sources", headers=admin_headers)
        assert list_resp.status_code == 200
        by_key = {item["provider_key"]: item for item in list_resp.json()["items"]}

        # Healthy OpenAlex mock probe
        healthy_transport = httpx.MockTransport(
            lambda _req: httpx.Response(
                200,
                json={"results": [{"id": "W123", "title": "Sensor Mesh", "doi": "10.1000/test"}]},
            )
        )
        rate_limited_transport = httpx.MockTransport(
            lambda _req: httpx.Response(429, headers={"Retry-After": "10"})
        )
        unavailable_transport = httpx.MockTransport(
            lambda _req: httpx.Response(503, text="Backend upstream overloaded secret=xyz123")
        )

        with patch(
            "app.services.admin_data_sources_service._build_health_probe_provider"
        ) as probe_factory:
            # 1. OpenAlex -> healthy
            probe_factory.return_value = OpenAlexSearchProvider(
                settings=Settings(enable_openalex=True, search_max_retries=0),
                http_client=httpx.AsyncClient(transport=healthy_transport),
            )
            oa_hc = client.post(
                f"/api/v1/admin/data-sources/{by_key['openalex']['source_config_id']}/health-check",
                headers=admin_headers,
            )
            assert oa_hc.status_code == 200
            assert oa_hc.json()["status"] == "healthy"
            assert oa_hc.json()["data_source"]["last_health_checked_at"] is not None
            assert oa_hc.json()["data_source"]["last_health_error"] is None

            # 2. Crossref HTTP 429 -> degraded
            probe_factory.return_value = CrossrefSearchProvider(
                settings=Settings(enable_crossref=True, search_max_retries=0),
                http_client=httpx.AsyncClient(transport=rate_limited_transport),
            )
            cr_hc = client.post(
                f"/api/v1/admin/data-sources/{by_key['crossref']['source_config_id']}/health-check",
                headers=admin_headers,
            )
            assert cr_hc.status_code == 200
            assert cr_hc.json()["status"] == "degraded"
            assert "429" in (cr_hc.json()["data_source"]["last_health_error"] or "")

            # 3. arXiv HTTP 503 -> unavailable (app stays healthy, no stack trace)
            probe_factory.return_value = ArxivSearchProvider(
                settings=Settings(enable_arxiv=True, search_max_retries=0),
                http_client=httpx.AsyncClient(transport=unavailable_transport),
            )
            ax_hc = client.post(
                f"/api/v1/admin/data-sources/{by_key['arxiv']['source_config_id']}/health-check",
                headers=admin_headers,
            )
            assert ax_hc.status_code == 200
            assert ax_hc.json()["status"] == "unavailable"
            assert "Traceback" not in ax_hc.text
            assert "xyz123" not in ax_hc.text

        # 4. Demo Patent Corpus -> offline file check -> healthy
        demo_hc = client.post(
            f"/api/v1/admin/data-sources/{by_key['demo_patent_corpus']['source_config_id']}/health-check",
            headers=admin_headers,
        )
        assert demo_hc.status_code == 200
        assert demo_hc.json()["status"] == "healthy"

        # 5. PatentsView: disabled -> disabled; enabled without key -> not_configured
        pv_id = by_key["patentsview"]["source_config_id"]
        pv_disabled_hc = client.post(
            f"/api/v1/admin/data-sources/{pv_id}/health-check", headers=admin_headers
        )
        assert pv_disabled_hc.status_code == 200
        assert pv_disabled_hc.json()["status"] == "disabled"

        client.patch(
            f"/api/v1/admin/data-sources/{pv_id}",
            headers=admin_headers,
            json={"is_enabled": True},
        )
        with patch(
            "app.services.admin_data_sources_service.get_settings",
            return_value=Settings(patentsview_api_key=""),
        ):
            pv_nokey_hc = client.post(
                f"/api/v1/admin/data-sources/{pv_id}/health-check", headers=admin_headers
            )
            assert pv_nokey_hc.status_code == 200
            assert pv_nokey_hc.json()["status"] == "not_configured"
            assert "PATENTSVIEW_API_KEY" in pv_nokey_hc.json()["summary"]

        # Re-disabling OpenAlex clears stale 'healthy' and resets status to 'disabled'
        oa_re = client.patch(
            f"/api/v1/admin/data-sources/{by_key['openalex']['source_config_id']}",
            headers=admin_headers,
            json={"is_enabled": False},
        )
        assert oa_re.json()["last_health_status"] == "disabled"
        # Re-enabling does not falsely mark as healthy
        oa_on = client.patch(
            f"/api/v1/admin/data-sources/{by_key['openalex']['source_config_id']}",
            headers=admin_headers,
            json={"is_enabled": True},
        )
        assert oa_on.json()["last_health_status"] is None

        assert any(a.action == "data_source_health_checked" for a in db.activity_logs)
    finally:
        app.dependency_overrides.clear()


def test_m9_system_logs_rbac_filters_pagination_date_range_and_secret_path_redaction() -> None:
    db = _InMemoryM94Session()
    admin_headers = _headers(db.admin)
    user_headers = _headers(db.user)
    now = datetime.now(timezone.utc)

    log1 = SystemLog(
        log_id=uuid.uuid4(),
        user_id=db.user.user_id,
        level="INFO",
        module="auth",
        message="User session login succeeded",
        metadata_json={"safe_note": "ok"},
        created_at=now - timedelta(days=3),
    )
    log2 = SystemLog(
        log_id=uuid.uuid4(),
        user_id=db.user.user_id,
        level="WARNING",
        module="discovery",
        message=r"Crossref warning X-Api-Key: pv-secret-999 reading C:\Users\secret\file.txt",
        metadata_json={
            "api_key": "pv-secret-999",
            "provider": "crossref",
            "file_path": "/var/app/storage/secret.pdf",
        },
        created_at=now - timedelta(days=1),
    )
    log3 = SystemLog(
        log_id=uuid.uuid4(),
        user_id=db.user.user_id,
        level="ERROR",
        module="pipeline",
        message=(
            "Pipeline failed for postgres://ipr:DbPassSecret@127.0.0.1:5432/ipr "
            "Bearer eyJhbGciOiShouldHide "
            r"F:\Udit Minor 1\IPR-Guide\backend\storage\reports\out.pdf "
            "Traceback (most recent call last):\n  File 'secret.py', line 1"
        ),
        metadata_json={
            "password": "SuperPassword123!",
            "reset_token": "raw-reset-token-xyz",
            "stage": "discovering_prior_art",
        },
        created_at=now,
    )
    log4 = SystemLog(
        log_id=uuid.uuid4(),
        user_id=db.admin.user_id,
        level="ERROR",
        module="pipeline",
        message="Pipeline retry scheduled after timeout",
        metadata_json=None,
        created_at=now - timedelta(minutes=5),
    )
    db.system_logs = {
        log1.log_id: log1,
        log2.log_id: log2,
        log3.log_id: log3,
        log4.log_id: log4,
    }

    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)

        # 1. RBAC protection: 401 unauthenticated, 403 ordinary user
        assert client.get("/api/v1/admin/system-logs").status_code == 401
        assert client.get("/api/v1/admin/system-logs", headers=user_headers).status_code == 403
        assert client.get(f"/api/v1/admin/system-logs/{log3.log_id}").status_code == 401
        assert (
            client.get(
                f"/api/v1/admin/system-logs/{log3.log_id}", headers=user_headers
            ).status_code
            == 403
        )

        # 2. Pagination + newest-first list + full secret & local path scrubbing
        page1 = client.get("/api/v1/admin/system-logs?limit=2&offset=0", headers=admin_headers)
        assert page1.status_code == 200
        p1_data = page1.json()
        assert p1_data["total"] == 4
        assert len(p1_data["items"]) == 2
        assert p1_data["items"][0]["log_id"] == str(log3.log_id)
        assert p1_data["items"][1]["log_id"] == str(log4.log_id)

        # 3. Severity + Module + Search filters
        err_pipe = client.get(
            "/api/v1/admin/system-logs?level=ERROR&module=pipeline&q=retry",
            headers=admin_headers,
        )
        assert err_pipe.status_code == 200
        assert err_pipe.json()["total"] == 1
        assert err_pipe.json()["items"][0]["log_id"] == str(log4.log_id)

        # 4. Date range filters & invalid range -> 422
        day_start = (now - timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
        day_end = (now + timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
        ranged = client.get(
            f"/api/v1/admin/system-logs?start_date={day_start}&end_date={day_end}",
            headers=admin_headers,
        )
        assert ranged.status_code == 200
        assert ranged.json()["total"] == 2

        bad_range = client.get(
            f"/api/v1/admin/system-logs?start_date={day_end}&end_date={day_start}",
            headers=admin_headers,
        )
        assert bad_range.status_code == 422

        # 5. Detail inspection strictly scrubs secrets, stack traces, and filesystem paths
        d2 = client.get(f"/api/v1/admin/system-logs/{log2.log_id}", headers=admin_headers)
        d3 = client.get(f"/api/v1/admin/system-logs/{log3.log_id}", headers=admin_headers)
        assert d2.status_code == 200 and d3.status_code == 200

        combined_payloads = page1.text + d2.text + d3.text
        for forbidden in (
            "pv-secret-999",
            "DbPassSecret",
            "eyJhbGciOiShouldHide",
            "SuperPassword123!",
            "raw-reset-token-xyz",
            "Udit Minor 1",
            r"C:\Users\secret",
            "/var/app/storage/secret.pdf",
            "Traceback (most recent call last):",
        ):
            assert forbidden not in combined_payloads

        assert d2.json()["metadata_json"]["api_key"] == "[REDACTED]"
        assert d2.json()["metadata_json"]["file_path"] == "[REDACTED]"
        assert d2.json()["metadata_json"]["provider"] == "crossref"
        assert d3.json()["metadata_json"]["password"] == "[REDACTED]"
        assert d3.json()["metadata_json"]["reset_token"] == "[REDACTED]"
        assert d3.json()["metadata_json"]["stage"] == "discovering_prior_art"

        # Unknown log ID -> 404
        assert (
            client.get(
                f"/api/v1/admin/system-logs/{uuid.uuid4()}", headers=admin_headers
            ).status_code
            == 404
        )
    finally:
        app.dependency_overrides.clear()
