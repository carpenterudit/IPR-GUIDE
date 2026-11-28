"""Tests for private PDF report storage security, M7 endpoints, RBAC, and failure cleanup."""

from __future__ import annotations

import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from unittest.mock import patch

import fitz
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.database import get_db
from app.core.exceptions import AppException
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.analysis import Analysis, Report
from app.models.invention import Invention
from app.models.system import SystemLog
from app.models.user import User
from app.services import report_service
from app.services.report.report_helpers import (
    resolve_private_report_path,
    sanitize_download_filename,
)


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


class _InMemoryReportSession:
    """Thread-safe unit-test double for M7 report API tests (NOT SQLite)."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.users: dict[uuid.UUID, User] = {}
        self.inventions: dict[uuid.UUID, Invention] = {}
        self.analyses: dict[uuid.UUID, Analysis] = {}
        self.reports: dict[uuid.UUID, Report] = {}
        self.logs: list[SystemLog] = []
        self._pending: list[Any] = []
        self._pending_deletes: list[Any] = []

    def add(self, obj: Any) -> None:
        self._pending.append(obj)

    def delete(self, obj: Any) -> None:
        self._pending_deletes.append(obj)

    def flush(self) -> None:
        now = datetime.now(timezone.utc)
        for obj in list(self._pending):
            if isinstance(obj, Report):
                if obj.report_id is None:
                    obj.report_id = uuid.uuid4()
                if obj.generated_at is None:
                    obj.generated_at = now
                obj.invention = self.inventions.get(obj.invention_id)
                self.reports[obj.report_id] = obj
            elif isinstance(obj, SystemLog):
                if obj.log_id is None:
                    obj.log_id = uuid.uuid4()
                self.logs.append(obj)
        self._pending.clear()

        for obj in list(self._pending_deletes):
            if isinstance(obj, Report):
                self.reports.pop(obj.report_id, None)
        self._pending_deletes.clear()

    def commit(self) -> None:
        self.flush()

    def rollback(self) -> None:
        self._pending.clear()
        self._pending_deletes.clear()

    def refresh(self, _obj: Any) -> None:
        pass

    def close(self) -> None:
        pass

    def execute(self, stmt: Any) -> _FakeResult:
        compiled = stmt.compile()
        params = compiled.params
        sql_text = str(compiled)

        if "FROM users" in sql_text:
            for k, v in params.items():
                if k.startswith("user_id"):
                    return _FakeResult(scalar=self.users.get(v))

        if "FROM inventions" in sql_text:
            for k, v in params.items():
                if k.startswith("invention_id"):
                    return _FakeResult(scalar=self.inventions.get(v))

        if "FROM analyses" in sql_text:
            return _FakeResult(scalar=None)

        if "FROM invention_search_runs" in sql_text:
            return _FakeResult(scalar=None)

        if "FROM comparisons" in sql_text or "FROM documentation_gaps" in sql_text or "FROM recommendations" in sql_text:
            return _FakeResult(items=[])

        if "FROM reports" in sql_text:
            if "reports.report_id =" in sql_text:
                rid = next(v for k, v in params.items() if k.startswith("report_id"))
                return _FakeResult(scalar=self.reports.get(rid))
            inv_id = next(v for k, v in params.items() if k.startswith("invention_id"))
            rows = [r for r in self.reports.values() if r.invention_id == inv_id]
            rows.sort(key=lambda r: (r.report_version, r.generated_at), reverse=True)
            return _FakeResult(items=rows)

        return _FakeResult()


def _seed_report_fixture(db: _InMemoryReportSession) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    owner = User(
        user_id=uuid.uuid4(),
        name="Report Owner",
        email="rep_owner@example.com",
        password_hash=hash_password("StrongPass123!"),
        role="user",
        user_category="inventor",
        is_active=True,
    )
    other = User(
        user_id=uuid.uuid4(),
        name="Other User",
        email="rep_other@example.com",
        password_hash=hash_password("StrongPass123!"),
        role="user",
        user_category="student",
        is_active=True,
    )
    admin = User(
        user_id=uuid.uuid4(),
        name="Admin User",
        email="rep_admin@example.com",
        password_hash=hash_password("StrongPass123!"),
        role="admin",
        user_category="researcher",
        is_active=True,
    )
    db.users = {owner.user_id: owner, other.user_id: other, admin.user_id: admin}

    inv = Invention(
        invention_id=uuid.uuid4(),
        user_id=owner.user_id,
        title="Acoustic Water Leak Sensor ../../etc/passwd",
        technical_field="Civil IoT",
        problem_statement="Subsurface pipe bursts cause undetected water loss.",
        proposed_solution="Edge accelerometer + acoustic spectral classifier on clamp-on collar.",
        description="Real-time clamp-on collar monitors vibration spectra across pressurized mains.",
        key_features=["Clamp-on piezoelectric collar", "Edge FFT spectral classifier"],
        keywords=["acoustic", "leak", "pipeline"],
        status="submitted",
        documents=[],
        created_at=now,
        updated_at=now,
    )
    db.inventions[inv.invention_id] = inv
    return {
        "owner": owner,
        "other": other,
        "admin": admin,
        "invention": inv,
        "owner_token": create_access_token(owner.user_id, owner.role)[0],
        "other_token": create_access_token(other.user_id, other.role)[0],
        "admin_token": create_access_token(admin.user_id, admin.role)[0],
    }


def test_storage_path_traversal_and_uuid_filename_security(tmp_path: Path) -> None:
    cfg = Settings(
        database_url="postgresql+psycopg://u:p@127.0.0.1:5432/db",
        report_dir=str(tmp_path / "private_reports"),
    )
    uid = uuid.uuid4()

    safe_dl = sanitize_download_filename("../../secret\\..\\evil title.pdf", version=2)
    assert ".." not in safe_dl and "/" not in safe_dl and "\\" not in safe_dl
    assert safe_dl.endswith("_v2.pdf")

    valid_key = f"{uuid.uuid4().hex}.pdf"
    resolved = resolve_private_report_path(uid, valid_key, settings=cfg)
    assert resolved.parent == (tmp_path / "private_reports" / str(uid)).resolve()

    for evil_key in ("../escape.pdf", "..\\escape.pdf", "nested/file.pdf", "not_pdf.txt"):
        with pytest.raises(AppException) as exc:
            resolve_private_report_path(uid, evil_key, settings=cfg)
        assert exc.value.status_code == 400


def test_m7_report_api_lifecycle_ownership_duplicate_and_failure_cleanup(tmp_path: Path) -> None:
    db = _InMemoryReportSession()
    fx = _seed_report_fixture(db)
    inv_id = str(fx["invention"].invention_id)
    report_dir = tmp_path / "private_reports"
    cfg = Settings(
        database_url="postgresql+psycopg://u:p@127.0.0.1:5432/db",
        report_dir=str(report_dir),
    )

    app.dependency_overrides[get_db] = lambda: db
    try:
        with patch.object(report_service, "get_settings", return_value=cfg):
            client = TestClient(app)

            # Unauthenticated -> 401 across all 5 endpoints
            assert client.post(f"/api/v1/inventions/{inv_id}/reports").status_code == 401
            assert client.get(f"/api/v1/inventions/{inv_id}/reports").status_code == 401
            rand_id = str(uuid.uuid4())
            assert client.get(f"/api/v1/reports/{rand_id}").status_code == 401
            assert client.get(f"/api/v1/reports/{rand_id}/download").status_code == 401
            assert client.delete(f"/api/v1/reports/{rand_id}").status_code == 401

            # Non-owner -> 403
            other_headers = {"Authorization": f"Bearer {fx['other_token']}"}
            assert client.post(f"/api/v1/inventions/{inv_id}/reports", headers=other_headers).status_code == 403

            # Owner generates PDF report v1
            owner_headers = {"Authorization": f"Bearer {fx['owner_token']}"}
            gen_resp = client.post(f"/api/v1/inventions/{inv_id}/reports", headers=owner_headers)
            assert gen_resp.status_code == 201
            rep1 = gen_resp.json()
            rep1_id = rep1["report_id"]
            assert rep1["report_version"] == 1
            assert rep1["mime_type"] == "application/pdf"
            assert rep1["page_count"] >= 2
            assert rep1["file_size_bytes"] > 1000
            assert "private_reports" not in str(rep1)  # no server path exposed
            assert ".." not in rep1["file_name"]

            # Duplicate request without force_regenerate reuses v1
            dup_resp = client.post(
                f"/api/v1/inventions/{inv_id}/reports",
                headers=owner_headers,
                json={"force_regenerate": False},
            )
            assert dup_resp.status_code == 201
            assert dup_resp.json()["duplicate_reused"] is True
            assert dup_resp.json()["report_id"] == rep1_id

            # Cross-user access rejected on metadata, download, delete
            assert client.get(f"/api/v1/reports/{rep1_id}", headers=other_headers).status_code == 403
            assert client.get(f"/api/v1/reports/{rep1_id}/download", headers=other_headers).status_code == 403
            assert client.delete(f"/api/v1/reports/{rep1_id}", headers=other_headers).status_code == 403

            # Admin & Owner can list & inspect metadata
            admin_headers = {"Authorization": f"Bearer {fx['admin_token']}"}
            assert client.get(f"/api/v1/reports/{rep1_id}", headers=admin_headers).status_code == 200
            listed = client.get(f"/api/v1/inventions/{inv_id}/reports", headers=owner_headers)
            assert listed.status_code == 200 and listed.json()["total"] == 1

            # Download returns valid %PDF bytes and security headers
            dl = client.get(f"/api/v1/reports/{rep1_id}/download", headers=owner_headers)
            assert dl.status_code == 200
            assert dl.headers["content-type"] == "application/pdf"
            assert dl.headers.get("x-content-type-options") == "nosniff"
            assert "no-store" in dl.headers.get("cache-control", "")
            assert dl.content.startswith(b"%PDF-")
            with fitz.open(stream=dl.content, filetype="pdf") as pdf:
                assert pdf.page_count == rep1["page_count"]

            # Missing invention / missing report -> 404
            assert client.get(f"/api/v1/reports/{uuid.uuid4()}", headers=owner_headers).status_code == 404
            assert client.post(f"/api/v1/inventions/{uuid.uuid4()}/reports", headers=owner_headers).status_code == 404

            # Force regenerate -> v2
            v2_resp = client.post(
                f"/api/v1/inventions/{inv_id}/reports",
                headers=owner_headers,
                json={"force_regenerate": True},
            )
            assert v2_resp.status_code == 201 and v2_resp.json()["report_version"] == 2
            rep2_id = v2_resp.json()["report_id"]

            # Missing file on disk during download -> 404 REPORT_FILE_MISSING
            stored_row = db.reports[uuid.UUID(rep2_id)]
            stored_file = resolve_private_report_path(stored_row.user_id, stored_row.file_key, settings=cfg)
            stored_file.unlink()
            missing_dl = client.get(f"/api/v1/reports/{rep2_id}/download", headers=owner_headers)
            assert missing_dl.status_code == 404

            # Delete v1 removes DB row & private PDF file on disk
            del_resp = client.delete(f"/api/v1/reports/{rep1_id}", headers=owner_headers)
            assert del_resp.status_code == 200 and del_resp.json()["deleted"] is True
            assert uuid.UUID(rep1_id) not in db.reports

            # Generation failure leaves zero leftover .tmp or .pdf files
            before_files = list(report_dir.rglob("*")) if report_dir.exists() else []
            with patch(
                "app.services.report_service.generate_report_pdf_bytes",
                side_effect=RuntimeError("simulated pdf failure"),
            ):
                fail_resp = client.post(
                    f"/api/v1/inventions/{inv_id}/reports",
                    headers=owner_headers,
                    json={"force_regenerate": True},
                )
            assert fail_resp.status_code == 500
            after_files = list(report_dir.rglob("*")) if report_dir.exists() else []
            assert len(after_files) == len(before_files)
    finally:
        app.dependency_overrides.clear()
