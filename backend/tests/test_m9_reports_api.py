"""API, preview sanitization, isolation, download, and deletion tests for M9.2.2 My Reports & Preview."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.database import get_db
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.analysis import Report
from app.models.invention import Invention
from app.models.system import SystemLog
from app.models.user import User
from app.services import report_service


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


class _InMemoryMyReportsSession:
    """Thread-safe unit-test double for M9.2.2 global reports and preview endpoints (NOT SQLite)."""

    def __init__(self) -> None:
        self.users: dict[uuid.UUID, User] = {}
        self.inventions: dict[uuid.UUID, Invention] = {}
        self.reports: dict[uuid.UUID, Report] = {}
        self.logs: list[SystemLog] = []
        self._pending: list[Any] = []
        self._deletes: list[Any] = []

    def add(self, obj: Any) -> None:
        self._pending.append(obj)

    def delete(self, obj: Any) -> None:
        self._deletes.append(obj)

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

        for obj in list(self._deletes):
            if isinstance(obj, Report):
                self.reports.pop(obj.report_id, None)
        self._deletes.clear()

    def commit(self) -> None:
        self.flush()

    def rollback(self) -> None:
        self._pending.clear()
        self._deletes.clear()

    def refresh(self, _obj: Any) -> None:
        pass

    def close(self) -> None:
        pass

    def execute(self, stmt: Any) -> _FakeResult:
        compiled = stmt.compile()
        params = compiled.params
        sql_text = str(compiled)

        if "FROM users" in sql_text:
            uid = next((v for k, v in params.items() if k.startswith("user_id")), None)
            return _FakeResult(scalar=self.users.get(uid))

        if "FROM inventions" in sql_text and "FROM reports" not in sql_text:
            inv_id = next((v for k, v in params.items() if k.startswith("invention_id")), None)
            return _FakeResult(scalar=self.inventions.get(inv_id))

        if "FROM reports" in sql_text:
            if "reports.report_id =" in sql_text:
                rid = next((v for k, v in params.items() if k.startswith("report_id")), None)
                row = self.reports.get(rid)
                if row is not None and row.invention is None:
                    row.invention = self.inventions.get(row.invention_id)
                return _FakeResult(scalar=row)

            rows = list(self.reports.values())
            for r in rows:
                if r.invention is None:
                    r.invention = self.inventions.get(r.invention_id)

            uid_vals = [
                v
                for k, v in params.items()
                if k.startswith("user_id") and isinstance(v, uuid.UUID)
            ]
            if uid_vals:
                rows = [r for r in rows if r.user_id in uid_vals]

            inv_vals = [
                v
                for k, v in params.items()
                if k.startswith("invention_id") and isinstance(v, uuid.UUID)
            ]
            if inv_vals:
                rows = [r for r in rows if r.invention_id in inv_vals]

            rows.sort(key=lambda r: (r.generated_at, r.report_version), reverse=True)
            return _FakeResult(items=rows)

        return _FakeResult()


def _seed_reports_fixture(db: _InMemoryMyReportsSession, tmp_path: Path) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    user_a = User(
        user_id=uuid.uuid4(),
        name="Author A",
        email="rep_a@example.com",
        password_hash=hash_password("Pass123!"),
        role="user",
        user_category="inventor",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    user_b = User(
        user_id=uuid.uuid4(),
        name="Author B",
        email="rep_b@example.com",
        password_hash=hash_password("Pass123!"),
        role="user",
        user_category="student",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    admin = User(
        user_id=uuid.uuid4(),
        name="Report Admin",
        email="rep_admin@example.com",
        password_hash=hash_password("AdminPass123!"),
        role="admin",
        user_category="researcher",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db.users = {user_a.user_id: user_a, user_b.user_id: user_b, admin.user_id: admin}

    inv_a1 = Invention(
        invention_id=uuid.uuid4(),
        user_id=user_a.user_id,
        title="Smart Battery Thermal Controller",
        technical_field="Energy",
        problem_statement="Lithium battery overheating under fast charge cycles exceeding safe threshold.",
        proposed_solution="Liquid micro-channel cooling with PWM valve feedback control.",
        status="submitted",
        created_at=now,
        updated_at=now,
    )
    inv_a2 = Invention(
        invention_id=uuid.uuid4(),
        user_id=user_a.user_id,
        title="Ultrasonic Pipeline Leak Node",
        technical_field="IoT",
        problem_statement="Late municipal water pipe leak detection causes wasted clean water.",
        proposed_solution="Low-power ultrasonic acoustic edge node with LoRaWAN alert uplink.",
        status="draft",
        created_at=now,
        updated_at=now,
    )
    inv_b1 = Invention(
        invention_id=uuid.uuid4(),
        user_id=user_b.user_id,
        title="Private User B Biomedical Patch",
        technical_field="MedTech",
        problem_statement="Continuous sweat biomarker tracking requires passive sensing.",
        proposed_solution="Microfluidic enzymatic hydrogel sensor patch.",
        status="submitted",
        created_at=now,
        updated_at=now,
    )
    db.inventions = {
        inv_a1.invention_id: inv_a1,
        inv_a2.invention_id: inv_a2,
        inv_b1.invention_id: inv_b1,
    }

    return {
        "user_a": user_a,
        "user_b": user_b,
        "admin": admin,
        "inv_a1": inv_a1,
        "inv_a2": inv_a2,
        "inv_b1": inv_b1,
        "h_a": {"Authorization": f"Bearer {create_access_token(user_a.user_id, 'user')[0]}"},
        "h_b": {"Authorization": f"Bearer {create_access_token(user_b.user_id, 'user')[0]}"},
        "h_adm": {"Authorization": f"Bearer {create_access_token(admin.user_id, 'admin')[0]}"},
        "cfg": Settings(
            database_url="postgresql+psycopg://u:p@127.0.0.1:5432/db",
            report_dir=str(tmp_path / "my_reports"),
        ),
    }


def test_m9_my_reports_listing_filtering_pagination_and_isolation(tmp_path: Path) -> None:
    db = _InMemoryMyReportsSession()
    fx = _seed_reports_fixture(db, tmp_path)

    # Seed 3 reports for User A (different timestamps & inventions) and 1 for User B
    base_time = datetime.now(timezone.utc) - timedelta(hours=3)
    rep_a1_old = Report(
        report_id=uuid.uuid4(),
        user_id=fx["user_a"].user_id,
        invention_id=fx["inv_a1"].invention_id,
        report_title="IPR Preliminary Research Report — Smart Battery Thermal Controller",
        file_name="smart_battery_v1.pdf",
        file_key="k1.pdf",
        file_size_bytes=2048,
        mime_type="application/pdf",
        generation_status="completed",
        report_version=1,
        page_count=4,
        generated_at=base_time,
    )
    rep_a2 = Report(
        report_id=uuid.uuid4(),
        user_id=fx["user_a"].user_id,
        invention_id=fx["inv_a2"].invention_id,
        report_title="IPR Preliminary Research Report — Ultrasonic Pipeline Leak Node",
        file_name="ultrasonic_leak_v1.pdf",
        file_key="k2.pdf",
        file_size_bytes=3072,
        mime_type="application/pdf",
        generation_status="completed",
        report_version=1,
        page_count=5,
        generated_at=base_time + timedelta(hours=1),
    )
    rep_a1_new = Report(
        report_id=uuid.uuid4(),
        user_id=fx["user_a"].user_id,
        invention_id=fx["inv_a1"].invention_id,
        report_title="IPR Preliminary Research Report — Smart Battery Thermal Controller",
        file_name="smart_battery_v2.pdf",
        file_key="k3.pdf",
        file_size_bytes=4096,
        mime_type="application/pdf",
        generation_status="completed",
        report_version=2,
        page_count=6,
        generated_at=base_time + timedelta(hours=2),
    )
    rep_b1 = Report(
        report_id=uuid.uuid4(),
        user_id=fx["user_b"].user_id,
        invention_id=fx["inv_b1"].invention_id,
        report_title="IPR Preliminary Research Report — Private User B Biomedical Patch",
        file_name="patch_v1.pdf",
        file_key="kb1.pdf",
        file_size_bytes=1500,
        mime_type="application/pdf",
        generation_status="completed",
        report_version=1,
        page_count=3,
        generated_at=base_time + timedelta(hours=3),
    )
    for r in (rep_a1_old, rep_a2, rep_a1_new, rep_b1):
        r.invention = db.inventions[r.invention_id]
        db.reports[r.report_id] = r

    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)

        # Unauthenticated rejection -> 401
        assert client.get("/api/v1/reports").status_code == 401

        # User A lists strictly own 3 reports, sorted newest-first
        resp_a = client.get("/api/v1/reports", headers=fx["h_a"])
        assert resp_a.status_code == 200
        body_a = resp_a.json()
        assert body_a["total"] == 3
        assert [item["report_id"] for item in body_a["items"]] == [
            str(rep_a1_new.report_id),
            str(rep_a2.report_id),
            str(rep_a1_old.report_id),
        ]
        assert body_a["items"][0]["invention_title"] == fx["inv_a1"].title
        assert "file_key" not in resp_a.text

        # Pagination: limit=2, offset=1
        page_resp = client.get("/api/v1/reports?limit=2&offset=1", headers=fx["h_a"])
        assert page_resp.status_code == 200
        assert page_resp.json()["total"] == 3
        assert [i["report_id"] for i in page_resp.json()["items"]] == [
            str(rep_a2.report_id),
            str(rep_a1_old.report_id),
        ]

        # Invention filter + q title filter
        inv_filtered = client.get(
            f"/api/v1/reports?invention_id={fx['inv_a2'].invention_id}",
            headers=fx["h_a"],
        )
        assert inv_filtered.status_code == 200
        assert inv_filtered.json()["total"] == 1
        assert inv_filtered.json()["items"][0]["report_id"] == str(rep_a2.report_id)

        q_filtered = client.get("/api/v1/reports?q=thermal", headers=fx["h_a"])
        assert q_filtered.status_code == 200 and q_filtered.json()["total"] == 2

        # Cross-user isolation: User B only sees rep_b1, cannot filter inv_a1 or request all_users
        resp_b = client.get("/api/v1/reports", headers=fx["h_b"])
        assert resp_b.status_code == 200 and resp_b.json()["total"] == 1
        assert resp_b.json()["items"][0]["report_id"] == str(rep_b1.report_id)
        assert (
            client.get(
                f"/api/v1/reports?invention_id={fx['inv_a1'].invention_id}",
                headers=fx["h_b"],
            ).status_code
            == 403
        )
        assert client.get("/api/v1/reports?all_users=true", headers=fx["h_b"]).status_code == 403

        # Admin default sees own (0), explicit all_users=true sees all 4
        assert client.get("/api/v1/reports", headers=fx["h_adm"]).json()["total"] == 0
        assert client.get("/api/v1/reports?all_users=true", headers=fx["h_adm"]).json()["total"] == 4
    finally:
        app.dependency_overrides.clear()


def test_m9_preview_legacy_missing_snapshots_download_and_delete(tmp_path: Path) -> None:
    db = _InMemoryMyReportsSession()
    fx = _seed_reports_fixture(db, tmp_path)
    cfg = fx["cfg"]

    app.dependency_overrides[get_db] = lambda: db
    try:
        with patch.object(report_service, "get_settings", return_value=cfg):
            client = TestClient(app)

            # 1. Generate a fresh report -> stores canonical Sections A-K in report_snapshot
            gen_resp = client.post(
                f"/api/v1/inventions/{fx['inv_a1'].invention_id}/reports",
                headers=fx["h_a"],
                json={},
            )
            assert gen_resp.status_code == 201
            full_report_id = gen_resp.json()["report_id"]

            # 2. Preview endpoint returns full structured sections A-K WITHOUT regenerating PDF
            with patch(
                "app.services.report_service.generate_report_pdf_bytes",
                side_effect=AssertionError("Must never regenerate PDF on preview"),
            ):
                prev_full = client.get(f"/api/v1/reports/{full_report_id}", headers=fx["h_a"])
            assert prev_full.status_code == 200
            pdata = prev_full.json()
            assert pdata["preview_available"] is True
            assert pdata["preview_mode"] == "full_snapshot"
            codes = [s["code"] for s in pdata["preview_sections"]]
            assert codes == ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K"]
            assert pdata["invention_title"] == fx["inv_a1"].title
            assert "file_key" not in prev_full.text and str(tmp_path) not in prev_full.text
            # Missing M4-M6 stages marked unavailable cleanly instead of fabricated
            sec_d = next(s for s in pdata["preview_sections"] if s["code"] == "D")
            assert sec_d["available"] is False and "not performed" in sec_d["empty_reason"].lower()

            # 3. Legacy M7 snapshot (counts/flags only) handles preview gracefully & strips unsafe HTML
            legacy_rep = Report(
                report_id=uuid.uuid4(),
                user_id=fx["user_a"].user_id,
                invention_id=fx["inv_a1"].invention_id,
                report_title="Legacy <script>alert(1)</script>Report",
                file_name="legacy_v1.pdf",
                file_key="legacy1.pdf",
                file_size_bytes=1200,
                mime_type="application/pdf",
                generation_status="completed",
                report_version=1,
                page_count=3,
                report_snapshot={
                    "invention_title": "Smart Battery Thermal Controller",
                    "feature_count": 4,
                    "sources_count": 2,
                    "sections_available": {"invention_details": True, "ai_feature_analysis": True},
                },
                generated_at=datetime.now(timezone.utc) - timedelta(days=1),
            )
            legacy_rep.invention = fx["inv_a1"]
            db.reports[legacy_rep.report_id] = legacy_rep

            prev_legacy = client.get(f"/api/v1/reports/{legacy_rep.report_id}", headers=fx["h_a"])
            assert prev_legacy.status_code == 200
            ldata = prev_legacy.json()
            assert ldata["preview_mode"] == "legacy_summary"
            assert "<script>" not in str(ldata["preview_sections"])
            sec_b_leg = next(s for s in ldata["preview_sections"] if s["code"] == "B")
            assert any(kv["label"] == "Extracted Features" and kv["value"] == "4" for kv in sec_b_leg["key_values"])

            # 4. Missing/None snapshot -> metadata_only without fabrication
            empty_snap_rep = Report(
                report_id=uuid.uuid4(),
                user_id=fx["user_a"].user_id,
                invention_id=fx["inv_a2"].invention_id,
                report_title="Empty Snapshot Report",
                file_name="empty_v1.pdf",
                file_key="empty1.pdf",
                file_size_bytes=900,
                mime_type="application/pdf",
                generation_status="completed",
                report_version=1,
                report_snapshot=None,
                generated_at=datetime.now(timezone.utc) - timedelta(days=2),
            )
            empty_snap_rep.invention = fx["inv_a2"]
            db.reports[empty_snap_rep.report_id] = empty_snap_rep

            prev_empty = client.get(f"/api/v1/reports/{empty_snap_rep.report_id}", headers=fx["h_a"])
            assert prev_empty.status_code == 200
            assert prev_empty.json()["preview_mode"] == "metadata_only"

            # 5. Cross-user preview, download, and delete all return 403
            assert client.get(f"/api/v1/reports/{full_report_id}", headers=fx["h_b"]).status_code == 403
            assert client.get(f"/api/v1/reports/{full_report_id}/download", headers=fx["h_b"]).status_code == 403
            assert client.delete(f"/api/v1/reports/{full_report_id}", headers=fx["h_b"]).status_code == 403

            # 6. Owner PDF download streams valid %PDF + security headers
            dl = client.get(f"/api/v1/reports/{full_report_id}/download", headers=fx["h_a"])
            assert dl.status_code == 200
            assert dl.headers["content-type"].startswith("application/pdf")
            assert dl.headers["x-content-type-options"] == "nosniff"
            assert "no-store" in dl.headers["cache-control"]
            assert dl.content.startswith(b"%PDF")

            # 7. Owner deletion removes DB row & stored disk file cleanly
            saved_file = tmp_path / "my_reports" / str(fx["user_a"].user_id) / db.reports[uuid.UUID(full_report_id)].file_key
            assert saved_file.exists()
            del_resp = client.delete(f"/api/v1/reports/{full_report_id}", headers=fx["h_a"])
            assert del_resp.status_code == 200 and del_resp.json()["deleted"] is True
            assert not saved_file.exists()
            assert client.get(f"/api/v1/reports/{full_report_id}", headers=fx["h_a"]).status_code == 404
    finally:
        app.dependency_overrides.clear()
