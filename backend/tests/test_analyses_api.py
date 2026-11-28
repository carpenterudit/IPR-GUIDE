"""API tests for M4 analysis endpoints, duplicate guard, ownership, RBAC, and failure handling."""

from __future__ import annotations

import threading
import uuid
from datetime import datetime, timezone
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.database import get_db
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.analysis import Analysis, ExtractedFeature
from app.models.invention import Document, Invention
from app.models.system import SystemLog
from app.models.user import User
from app.services.ai.base import AIProviderError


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


class _InMemoryAnalysisSession:
    """Thread-safe unit-test double for Invention + Document + Analysis + ExtractedFeature."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.users: dict[uuid.UUID, User] = {}
        self.inventions: dict[uuid.UUID, Invention] = {}
        self.documents: dict[uuid.UUID, Document] = {}
        self.analyses: dict[uuid.UUID, Analysis] = {}
        self.features: dict[uuid.UUID, ExtractedFeature] = {}
        self.logs: list[SystemLog] = []
        self._pending: list[Any] = []

    def add(self, obj: Any) -> None:
        self._pending.append(obj)

    def flush(self) -> None:
        now = datetime.now(timezone.utc)
        for obj in list(self._pending):
            if isinstance(obj, Analysis):
                if obj.analysis_id is None:
                    obj.analysis_id = uuid.uuid4()
                if obj.created_at is None:
                    obj.created_at = now
                if obj.extracted_features is None:
                    obj.extracted_features = []
                obj.invention = self.inventions.get(obj.invention_id)
                self.analyses[obj.analysis_id] = obj
            elif isinstance(obj, ExtractedFeature):
                if obj.feature_id is None:
                    obj.feature_id = uuid.uuid4()
                if obj.created_at is None:
                    obj.created_at = now
                self.features[obj.feature_id] = obj
                parent = self.analyses.get(obj.analysis_id)
                if parent is not None and obj not in parent.extracted_features:
                    parent.extracted_features.append(obj)
            elif isinstance(obj, SystemLog):
                if obj.log_id is None:
                    obj.log_id = uuid.uuid4()
                if obj.created_at is None:
                    obj.created_at = now
                self.logs.append(obj)
        self._pending.clear()

    def commit(self) -> None:
        self.flush()

    def rollback(self) -> None:
        self._pending.clear()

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
            if "analyses.analysis_id =" in sql_text:
                target_id = next(
                    v for k, v in params.items() if k.startswith("analysis_id")
                )
                return _FakeResult(scalar=self.analyses.get(target_id))

            rows = list(self.analyses.values())
            for k, v in params.items():
                if k.startswith("invention_id"):
                    rows = [r for r in rows if r.invention_id == v]
                elif k.startswith("input_hash"):
                    rows = [r for r in rows if r.input_hash == v]
                elif k.startswith("status"):
                    if isinstance(v, (list, tuple, set)):
                        rows = [r for r in rows if r.status in v]
                    else:
                        rows = [r for r in rows if r.status == v]
            rows.sort(key=lambda r: r.created_at, reverse=True)
            if "LIMIT" in sql_text:
                return _FakeResult(scalar=rows[0] if rows else None)
            return _FakeResult(items=rows)

        return _FakeResult()


@pytest.fixture()
def m4_client():
    fake_db = _InMemoryAnalysisSession()
    owner = User(
        user_id=uuid.uuid4(),
        name="Owner User",
        email="owner@example.com",
        password_hash=hash_password("Password123"),
        role="user",
        user_category="inventor",
        is_active=True,
    )
    other = User(
        user_id=uuid.uuid4(),
        name="Other User",
        email="other@example.com",
        password_hash=hash_password("Password123"),
        role="user",
        user_category="student",
        is_active=True,
    )
    admin = User(
        user_id=uuid.uuid4(),
        name="Admin User",
        email="admin@example.com",
        password_hash=hash_password("Password123"),
        role="admin",
        user_category="researcher",
        is_active=True,
    )
    for u in (owner, other, admin):
        fake_db.users[u.user_id] = u

    now = datetime.now(timezone.utc)
    inv = Invention(
        invention_id=uuid.uuid4(),
        user_id=owner.user_id,
        title="Acoustic Drone Noise Canceller",
        technical_field="Aerospace Acoustics",
        problem_statement="Multi-rotor delivery drones generate loud tonal blade noise.",
        proposed_solution="A phase-locked microphone array driving counter-phase piezoelectric actuators.",
        key_features=[
            "Phase-locked microphone ring",
            "Counter-phase piezoelectric stator actuators",
        ],
        advantages="Reduces acoustic signature by 9 dB in hover.",
        keywords=["drone", "noise cancellation", "piezoelectric"],
        status="submitted",
        created_at=now,
        updated_at=now,
    )
    doc = Document(
        document_id=uuid.uuid4(),
        invention_id=inv.invention_id,
        file_name="acoustics.txt",
        file_type="txt",
        mime_type="text/plain",
        file_size_bytes=120,
        sha256_checksum="a" * 64,
        storage_key="doc1.txt",
        extraction_status="completed",
        extraction_method="txt",
        extracted_text="Adaptive FPGA controller updates actuator phase at 20 kHz.",
        uploaded_at=now,
    )
    doc.invention = inv
    inv.documents = [doc]
    fake_db.inventions[inv.invention_id] = inv
    fake_db.documents[doc.document_id] = doc

    empty_inv = Invention(
        invention_id=uuid.uuid4(),
        user_id=owner.user_id,
        title="Empty Draft",
        status="draft",
        created_at=now,
        updated_at=now,
    )
    empty_inv.documents = []
    fake_db.inventions[empty_inv.invention_id] = empty_inv

    def _override_db():
        with fake_db.lock:
            yield fake_db

    mock_settings = Settings(llm_provider="mock")
    app.dependency_overrides[get_db] = _override_db

    t_owner, _ = create_access_token(owner.user_id, "user")
    t_other, _ = create_access_token(other.user_id, "user")
    t_admin, _ = create_access_token(admin.user_id, "admin")

    with (
        patch("app.services.analysis_service.get_settings", return_value=mock_settings),
        TestClient(app) as client,
    ):
        yield {
            "client": client,
            "db": fake_db,
            "inv_id": str(inv.invention_id),
            "empty_inv_id": str(empty_inv.invention_id),
            "h_owner": {"Authorization": f"Bearer {t_owner}"},
            "h_other": {"Authorization": f"Bearer {t_other}"},
            "h_admin": {"Authorization": f"Bearer {t_admin}"},
        }
    app.dependency_overrides.clear()


def test_analysis_endpoints_require_auth_and_enforce_ownership(m4_client) -> None:
    client = m4_client["client"]
    inv_id = m4_client["inv_id"]

    assert client.post(f"/api/v1/inventions/{inv_id}/analyze").status_code == 401
    assert client.get(f"/api/v1/inventions/{inv_id}/analyses").status_code == 401

    assert (
        client.post(
            f"/api/v1/inventions/{inv_id}/analyze",
            headers=m4_client["h_other"],
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/inventions/{inv_id}/analyses",
            headers=m4_client["h_other"],
        ).status_code
        == 403
    )


def test_insufficient_input_rejected_with_422(m4_client) -> None:
    res = m4_client["client"].post(
        f"/api/v1/inventions/{m4_client['empty_inv_id']}/analyze",
        headers=m4_client["h_owner"],
    )
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "INSUFFICIENT_INVENTION_INPUT"


def test_analyze_duplicate_prevention_force_rerun_and_get_features(m4_client) -> None:
    client = m4_client["client"]
    inv_id = m4_client["inv_id"]
    h_owner = m4_client["h_owner"]
    h_other = m4_client["h_other"]
    h_admin = m4_client["h_admin"]

    # First run creates analysis
    res1 = client.post(f"/api/v1/inventions/{inv_id}/analyze", headers=h_owner)
    assert res1.status_code == 200
    d1 = res1.json()
    assert d1["status"] == "completed"
    assert d1["duplicate_reused"] is False
    assert d1["is_fallback"] is True
    assert d1["extraction_method"] == "deterministic"
    assert "NOT constitute legal advice" in d1["legal_disclaimer"]
    assert len(d1["extracted_features"]) >= 2

    analysis_id = d1["analysis_id"]

    # Second run without force_rerun reuses existing analysis
    res2 = client.post(f"/api/v1/inventions/{inv_id}/analyze", headers=h_owner)
    assert res2.status_code == 200
    assert res2.json()["duplicate_reused"] is True
    assert res2.json()["analysis_id"] == analysis_id

    # Explicit force_rerun creates a fresh analysis
    res3 = client.post(
        f"/api/v1/inventions/{inv_id}/analyze",
        headers=h_owner,
        json={"force_rerun": True},
    )
    assert res3.status_code == 200
    assert res3.json()["duplicate_reused"] is False
    assert res3.json()["analysis_id"] != analysis_id

    # List analyses
    listed = client.get(f"/api/v1/inventions/{inv_id}/analyses", headers=h_owner)
    assert listed.status_code == 200
    assert listed.json()["total"] == 2

    # Get analysis & features (owner and admin allowed, other user 403)
    assert client.get(f"/api/v1/analyses/{analysis_id}", headers=h_owner).status_code == 200
    assert client.get(f"/api/v1/analyses/{analysis_id}", headers=h_admin).status_code == 200
    assert client.get(f"/api/v1/analyses/{analysis_id}", headers=h_other).status_code == 403

    feat_res = client.get(f"/api/v1/analyses/{analysis_id}/features", headers=h_owner)
    assert feat_res.status_code == 200
    assert feat_res.json()["total"] == len(d1["extracted_features"])
    assert client.get(f"/api/v1/analyses/{analysis_id}/features", headers=h_other).status_code == 403


def test_provider_failure_records_failed_analysis(m4_client) -> None:
    client = m4_client["client"]
    inv_id = m4_client["inv_id"]
    fake_db = m4_client["db"]

    with patch(
        "app.services.analysis_service.run_extraction_with_provider",
        new=AsyncMock(side_effect=AIProviderError("Gemini upstream unavailable")),
    ):
        res = client.post(
            f"/api/v1/inventions/{inv_id}/analyze",
            headers=m4_client["h_owner"],
            json={"force_rerun": True},
        )
    assert res.status_code == 502
    assert res.json()["error"]["code"] == "AI_EXTRACTION_FAILED"
    failed_rows = [a for a in fake_db.analyses.values() if a.status == "failed"]
    assert len(failed_rows) == 1
