"""API tests for M3 Invention CRUD, ownership/RBAC, and document upload/extraction."""

from __future__ import annotations

import io
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from unittest.mock import patch

import docx
import fitz
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.invention import Document, Invention
from app.models.system import SystemLog
from app.models.user import User


class _FakeResult:
    def __init__(self, items: list[Any] | None = None, scalar: Any = None) -> None:
        self._items = items or []
        self._scalar = scalar

    def scalar_one_or_none(self) -> Any:
        return self._scalar

    def scalar_one(self) -> Any:
        return self._scalar

    def scalars(self) -> "_FakeResult":
        return self

    def all(self) -> list[Any]:
        return self._items


class _InMemoryInventionSession:
    """Thread-safe unit-test double for Invention + Document queries (NOT SQLite)."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.users: dict[uuid.UUID, User] = {}
        self.inventions: dict[uuid.UUID, Invention] = {}
        self.documents: dict[uuid.UUID, Document] = {}
        self.logs: list[SystemLog] = []
        self._pending_add: list[Any] = []
        self._pending_delete: list[Any] = []
        self.fail_on_commit = False

    def add(self, obj: Any) -> None:
        self._pending_add.append(obj)

    def delete(self, obj: Any) -> None:
        self._pending_delete.append(obj)

    def flush(self) -> None:
        now = datetime.now(timezone.utc)
        for obj in list(self._pending_add):
            if isinstance(obj, Invention):
                if obj.invention_id is None:
                    obj.invention_id = uuid.uuid4()
                if obj.created_at is None:
                    obj.created_at = now
                obj.updated_at = now
                if obj.documents is None:
                    obj.documents = []
                self.inventions[obj.invention_id] = obj
            elif isinstance(obj, Document):
                if obj.document_id is None:
                    obj.document_id = uuid.uuid4()
                if obj.uploaded_at is None:
                    obj.uploaded_at = now
                self.documents[obj.document_id] = obj
                parent = self.inventions.get(obj.invention_id)
                if parent is not None:
                    obj.invention = parent
                    if obj not in parent.documents:
                        parent.documents.append(obj)
            elif isinstance(obj, SystemLog):
                if obj.log_id is None:
                    obj.log_id = uuid.uuid4()
                if obj.created_at is None:
                    obj.created_at = now
                self.logs.append(obj)
        self._pending_add.clear()

    def commit(self) -> None:
        if self.fail_on_commit:
            raise SQLAlchemyError("Simulated PostgreSQL commit failure")
        self.flush()
        for obj in list(self._pending_delete):
            if isinstance(obj, Invention):
                for doc in list(obj.documents or []):
                    self.documents.pop(doc.document_id, None)
                self.inventions.pop(obj.invention_id, None)
            elif isinstance(obj, Document):
                self.documents.pop(obj.document_id, None)
                parent = self.inventions.get(obj.invention_id)
                if parent and obj in parent.documents:
                    parent.documents.remove(obj)
        self._pending_delete.clear()

    def rollback(self) -> None:
        self._pending_add.clear()
        self._pending_delete.clear()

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

        if "FROM documents" in sql_text:
            for k, v in params.items():
                if k.startswith("document_id"):
                    return _FakeResult(scalar=self.documents.get(v))

        if "count(inventions.invention_id)" in sql_text or "FROM inventions" in sql_text:
            if "inventions.invention_id =" in sql_text:
                target_id = next(
                    v for k, v in params.items() if k.startswith("invention_id")
                )
                return _FakeResult(scalar=self.inventions.get(target_id))

            rows = list(self.inventions.values())
            for k, v in params.items():
                if k.startswith("user_id"):
                    rows = [r for r in rows if r.user_id == v]
                elif k.startswith("status") and "!=" not in sql_text:
                    rows = [r for r in rows if r.status == v]
                elif k.startswith("status") and "!=" in sql_text:
                    rows = [r for r in rows if r.status != v]
                elif k.startswith("title") or k.startswith("technical_field"):
                    needle = str(v).strip("%").lower()
                    rows = [
                        r
                        for r in rows
                        if needle in r.title.lower()
                        or (r.technical_field and needle in r.technical_field.lower())
                    ]

            rows.sort(key=lambda r: r.created_at, reverse=True)
            if "count(" in sql_text:
                return _FakeResult(scalar=len(rows))
            return _FakeResult(items=rows)

        return _FakeResult()


def _make_pdf_bytes() -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Biodegradable smart packaging film with freshness pH indicator.")
    out = doc.tobytes()
    doc.close()
    return out


def _make_docx_bytes() -> bytes:
    d = docx.Document()
    d.add_paragraph("Autonomous drone acoustic rotor noise cancellation array.")
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


@pytest.fixture()
def m3_client(tmp_path: Path):
    fake_db = _InMemoryInventionSession()

    user_a = User(
        user_id=uuid.uuid4(),
        name="Alice Inventor",
        email="alice@example.com",
        password_hash=hash_password("Password123"),
        role="user",
        user_category="inventor",
        is_active=True,
    )
    user_b = User(
        user_id=uuid.uuid4(),
        name="Bob Other",
        email="bob@example.com",
        password_hash=hash_password("Password123"),
        role="user",
        user_category="student",
        is_active=True,
    )
    admin_u = User(
        user_id=uuid.uuid4(),
        name="Admin User",
        email="admin@example.com",
        password_hash=hash_password("Password123"),
        role="admin",
        user_category="researcher",
        is_active=True,
    )
    for u in (user_a, user_b, admin_u):
        fake_db.users[u.user_id] = u

    token_a, _ = create_access_token(user_a.user_id, "user")
    token_b, _ = create_access_token(user_b.user_id, "user")
    token_admin, _ = create_access_token(admin_u.user_id, "admin")

    def _override_db():
        with fake_db.lock:
            yield fake_db

    test_settings = Settings(upload_dir=str(tmp_path), max_upload_mb=1)
    app.dependency_overrides[get_db] = _override_db
    with (
        patch("app.api.v1.inventions.get_settings", return_value=test_settings),
        patch("app.services.invention_service.get_settings", return_value=test_settings),
        patch("app.services.document_processor.get_settings", return_value=test_settings),
        TestClient(app) as client,
    ):
        yield {
            "client": client,
            "db": fake_db,
            "upload_dir": tmp_path,
            "headers_a": {"Authorization": f"Bearer {token_a}"},
            "headers_b": {"Authorization": f"Bearer {token_b}"},
            "headers_admin": {"Authorization": f"Bearer {token_admin}"},
        }
    app.dependency_overrides.clear()


def test_inventions_require_authentication(m3_client) -> None:
    client = m3_client["client"]
    assert client.get("/api/v1/inventions").status_code == 401
    assert client.post("/api/v1/inventions", json={"title": "Test"}).status_code == 401


def test_invention_crud_draft_submitted_archive_and_ownership(m3_client) -> None:
    client = m3_client["client"]
    ha = m3_client["headers_a"]
    hb = m3_client["headers_b"]
    h_admin = m3_client["headers_admin"]

    # Create draft
    res_create = client.post(
        "/api/v1/inventions",
        headers=ha,
        json={
            "title": "Edge Soil Moisture Probe",
            "technical_field": "AgriTech IoT",
            "problem_statement": "Manual soil moisture sampling wastes irrigation water.",
            "keywords": ["soil", "IoT"],
            "status": "draft",
        },
    )
    assert res_create.status_code == 201
    inv_id = res_create.json()["invention_id"]
    assert res_create.json()["status"] == "draft"

    # List owned
    res_list = client.get("/api/v1/inventions", headers=ha)
    assert res_list.status_code == 200
    assert res_list.json()["total"] == 1

    # User B cannot access or mutate User A's invention (403)
    assert client.get(f"/api/v1/inventions/{inv_id}", headers=hb).status_code == 403
    assert (
        client.patch(
            f"/api/v1/inventions/{inv_id}",
            headers=hb,
            json={"title": "Hijacked"},
        ).status_code
        == 403
    )
    assert client.delete(f"/api/v1/inventions/{inv_id}", headers=hb).status_code == 403

    # Admin CAN access User A's invention
    assert client.get(f"/api/v1/inventions/{inv_id}", headers=h_admin).status_code == 200

    # Update draft -> submitted
    res_patch = client.patch(
        f"/api/v1/inventions/{inv_id}",
        headers=ha,
        json={
            "proposed_solution": "Solar-powered dual-frequency capacitive sensor node.",
            "status": "submitted",
        },
    )
    assert res_patch.status_code == 200
    assert res_patch.json()["status"] == "submitted"

    # Archive invention (?archive=true)
    res_arch = client.delete(f"/api/v1/inventions/{inv_id}?archive=true", headers=ha)
    assert res_arch.status_code == 200
    assert res_arch.json()["status"] == "archived"

    # Excluded from default list, visible when status=archived
    assert client.get("/api/v1/inventions", headers=ha).json()["total"] == 0
    assert (
        client.get("/api/v1/inventions?status=archived", headers=ha).json()["total"] == 1
    )

    # Permanent delete
    res_del = client.delete(f"/api/v1/inventions/{inv_id}", headers=ha)
    assert res_del.status_code == 200
    assert client.get(f"/api/v1/inventions/{inv_id}", headers=ha).status_code == 404


def test_document_upload_pdf_docx_txt_errors_and_cleanup(m3_client) -> None:
    client = m3_client["client"]
    ha = m3_client["headers_a"]
    hb = m3_client["headers_b"]
    upload_dir: Path = m3_client["upload_dir"]

    inv_res = client.post(
        "/api/v1/inventions",
        headers=ha,
        json={"title": "Smart Packaging Film", "status": "draft"},
    )
    inv_id = inv_res.json()["invention_id"]

    # 1. Valid PDF upload
    pdf_up = client.post(
        f"/api/v1/inventions/{inv_id}/documents",
        headers=ha,
        files={"file": ("packaging_spec.pdf", _make_pdf_bytes(), "application/pdf")},
    )
    assert pdf_up.status_code == 201
    pdf_data = pdf_up.json()
    assert pdf_data["extraction_status"] == "completed"
    assert "freshness pH indicator" in pdf_data["extracted_text"]
    assert len(pdf_data["sha256_checksum"]) == 64
    # Must never expose server file paths or storage_key
    assert "storage_key" not in pdf_data
    assert str(upload_dir) not in pdf_up.text

    # 2. Valid DOCX upload
    docx_up = client.post(
        f"/api/v1/inventions/{inv_id}/documents",
        headers=ha,
        files={
            "file": (
                "rotor_notes.docx",
                _make_docx_bytes(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert docx_up.status_code == 201
    assert docx_up.json()["extraction_status"] == "completed"

    # 3. Valid TXT upload
    txt_up = client.post(
        f"/api/v1/inventions/{inv_id}/documents",
        headers=ha,
        files={"file": ("notes.txt", b"Thermal phase-change battery cooling jacket.", "text/plain")},
    )
    assert txt_up.status_code == 201
    assert txt_up.json()["extraction_status"] == "completed"

    # 4. List documents + ownership check on User B
    docs_list = client.get(f"/api/v1/inventions/{inv_id}/documents", headers=ha)
    assert docs_list.status_code == 200
    assert docs_list.json()["total"] == 3
    doc_id = pdf_data["document_id"]
    assert client.get(f"/api/v1/documents/{doc_id}", headers=hb).status_code == 403
    assert client.delete(f"/api/v1/documents/{doc_id}", headers=hb).status_code == 403

    # 5. Invalid spoofed file (400) & oversized file (413)
    bad_up = client.post(
        f"/api/v1/inventions/{inv_id}/documents",
        headers=ha,
        files={"file": ("malware.pdf", b"MZ\x90\x00exe", "application/pdf")},
    )
    assert bad_up.status_code == 400

    big_up = client.post(
        f"/api/v1/inventions/{inv_id}/documents",
        headers=ha,
        files={"file": ("huge.txt", b"X" * (1024 * 1024 + 10), "text/plain")},
    )
    assert big_up.status_code == 413

    # 6. Corrupted PDF returns 422 and persists failed status
    corrupt_up = client.post(
        f"/api/v1/inventions/{inv_id}/documents",
        headers=ha,
        files={"file": ("broken.pdf", b"%PDF-1.5\nbroken", "application/pdf")},
    )
    assert corrupt_up.status_code == 422
    assert corrupt_up.json()["error"]["code"] == "TEXT_EXTRACTION_FAILED"

    # 7. Delete single document removes file from disk
    files_before = list(upload_dir.rglob("*.*"))
    assert len(files_before) == 4
    del_doc = client.delete(f"/api/v1/documents/{doc_id}", headers=ha)
    assert del_doc.status_code == 200
    files_after_one = list(upload_dir.rglob("*.*"))
    assert len(files_after_one) == 3

    # 8. Delete invention cascades and cleans up all remaining disk files
    del_inv = client.delete(f"/api/v1/inventions/{inv_id}", headers=ha)
    assert del_inv.status_code == 200
    assert list(upload_dir.rglob("*.*")) == []


def test_db_failure_cleans_up_stored_upload_file(m3_client) -> None:
    client = m3_client["client"]
    fake_db = m3_client["db"]
    ha = m3_client["headers_a"]
    upload_dir: Path = m3_client["upload_dir"]

    inv_res = client.post(
        "/api/v1/inventions",
        headers=ha,
        json={"title": "Rollback Cleanup Test", "status": "draft"},
    )
    inv_id = inv_res.json()["invention_id"]

    fake_db.fail_on_commit = True
    try:
        res = client.post(
            f"/api/v1/inventions/{inv_id}/documents",
            headers=ha,
            files={"file": ("notes.txt", b"Valid text payload for rollback check.", "text/plain")},
        )
        assert res.status_code == 503
        # Stored file must have been cleaned up on DB failure
        assert list(upload_dir.rglob("*.*")) == []
    finally:
        fake_db.fail_on_commit = False
