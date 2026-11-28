"""API tests for M5 Prior Art Discovery endpoints, RBAC, ownership, and partial failures."""

from __future__ import annotations

import threading
import uuid
from datetime import datetime, timezone
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app.core.database import get_db
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.analysis import Analysis, ExtractedFeature, SourceDocument
from app.models.invention import Invention
from app.models.system import AnalysisSourceRun, InventionSearchRun, InventionSourceMatch, SystemLog
from app.models.user import User
from app.services.search.base import NormalizedSourceCandidate, ProviderSearchOutcome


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


class _InMemoryDiscoverySession:
    """Thread-safe unit-test double for M5 discovery & source models (NOT SQLite)."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.users: dict[uuid.UUID, User] = {}
        self.inventions: dict[uuid.UUID, Invention] = {}
        self.analyses: dict[uuid.UUID, Analysis] = {}
        self.sources: dict[uuid.UUID, SourceDocument] = {}
        self.search_runs: dict[uuid.UUID, InventionSearchRun] = {}
        self.provider_runs: dict[uuid.UUID, AnalysisSourceRun] = {}
        self.matches: dict[uuid.UUID, InventionSourceMatch] = {}
        self.logs: list[SystemLog] = []
        self._pending: list[Any] = []

    def add(self, obj: Any) -> None:
        self._pending.append(obj)

    def flush(self) -> None:
        now = datetime.now(timezone.utc)
        for obj in list(self._pending):
            if isinstance(obj, InventionSearchRun):
                if obj.search_run_id is None:
                    obj.search_run_id = uuid.uuid4()
                if obj.created_at is None:
                    obj.created_at = now
                obj.invention = self.inventions.get(obj.invention_id)
                if obj.provider_runs is None:
                    obj.provider_runs = []
                if obj.source_matches is None:
                    obj.source_matches = []
                self.search_runs[obj.search_run_id] = obj
            elif isinstance(obj, AnalysisSourceRun):
                if obj.run_id is None:
                    obj.run_id = uuid.uuid4()
                self.provider_runs[obj.run_id] = obj
                sr = self.search_runs.get(obj.search_run_id) if obj.search_run_id else None
                if sr is not None and obj not in sr.provider_runs:
                    sr.provider_runs.append(obj)
            elif isinstance(obj, SourceDocument):
                if obj.source_id is None:
                    obj.source_id = uuid.uuid4()
                if obj.retrieved_at is None:
                    obj.retrieved_at = now
                self.sources[obj.source_id] = obj
            elif isinstance(obj, InventionSourceMatch):
                if obj.match_id is None:
                    obj.match_id = uuid.uuid4()
                if obj.created_at is None:
                    obj.created_at = now
                obj.search_run = self.search_runs.get(obj.search_run_id)
                if obj.source_document is None:
                    obj.source_document = self.sources.get(obj.source_id)
                self.matches[obj.match_id] = obj
                if obj.search_run is not None and obj not in obj.search_run.source_matches:
                    obj.search_run.source_matches.append(obj)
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
            rows = [
                a
                for a in self.analyses.values()
                if a.invention_id == params.get("invention_id_1") and a.status == "completed"
            ]
            rows.sort(key=lambda r: r.created_at, reverse=True)
            return _FakeResult(scalar=rows[0] if rows else None)

        if "FROM source_documents" in sql_text:
            if "source_documents.source_id =" in sql_text:
                sid = next(v for k, v in params.items() if k.startswith("source_id"))
                return _FakeResult(scalar=self.sources.get(sid))
            if "source_documents.doi =" in sql_text:
                doi_val = next(v for k, v in params.items() if k.startswith("doi"))
                found = next((s for s in self.sources.values() if s.doi == doi_val), None)
                return _FakeResult(scalar=found)
            if "source_documents.external_id =" in sql_text:
                prov = params.get("source_provider_1")
                ext = params.get("external_id_1")
                found = next(
                    (
                        s
                        for s in self.sources.values()
                        if s.source_provider == prov and s.external_id == ext
                    ),
                    None,
                )
                return _FakeResult(scalar=found)

        if "FROM invention_search_runs" in sql_text:
            if "invention_search_runs.search_run_id =" in sql_text:
                rid = next(v for k, v in params.items() if k.startswith("search_run_id"))
                return _FakeResult(scalar=self.search_runs.get(rid))
            inv_id = next(v for k, v in params.items() if k.startswith("invention_id"))
            rows = [r for r in self.search_runs.values() if r.invention_id == inv_id]
            rows.sort(key=lambda r: r.created_at, reverse=True)
            if "LIMIT" in sql_text:
                return _FakeResult(scalar=rows[0] if rows else None)
            return _FakeResult(items=rows)

        if "FROM invention_source_matches" in sql_text:
            sid = next(v for k, v in params.items() if k.startswith("source_id"))
            rows = [m for m in self.matches.values() if m.source_id == sid]
            return _FakeResult(items=rows)

        return _FakeResult()


@pytest.fixture()
def m5_client():
    fake_db = _InMemoryDiscoverySession()
    owner = User(
        user_id=uuid.uuid4(),
        name="Owner User",
        email="owner-m5@example.com",
        password_hash=hash_password("Password123"),
        role="user",
        user_category="inventor",
        is_active=True,
    )
    other = User(
        user_id=uuid.uuid4(),
        name="Other User",
        email="other-m5@example.com",
        password_hash=hash_password("Password123"),
        role="user",
        user_category="student",
        is_active=True,
    )
    admin = User(
        user_id=uuid.uuid4(),
        name="Admin User",
        email="admin-m5@example.com",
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
        title="Dual-Frequency Capacitive Soil Moisture Probe",
        technical_field="AgriTech IoT",
        problem_statement="Salinity drift degrades agricultural soil moisture readings.",
        proposed_solution="Dual-frequency capacitive sensing with LoRaWAN solar telemetry.",
        key_features=["Dual-frequency capacitive probe", "LoRaWAN telemetry"],
        keywords=["soil moisture", "capacitive probe", "lorawan"],
        status="submitted",
        created_at=now,
        updated_at=now,
    )
    inv.documents = []
    fake_db.inventions[inv.invention_id] = inv

    analysis = Analysis(
        analysis_id=uuid.uuid4(),
        invention_id=inv.invention_id,
        status="completed",
        current_stage="completed",
        progress_percent=100,
        search_keywords=["soil moisture", "capacitive", "lorawan"],
        created_at=now,
    )
    feat = ExtractedFeature(
        feature_id=uuid.uuid4(),
        analysis_id=analysis.analysis_id,
        feature_code="F1",
        feature_name="Dual-Frequency Capacitive Probe",
        feature_text="Compensates for salinity drift in soil.",
        feature_type="core_feature",
        confidence_score=0.9,
        extraction_method="ai",
        created_at=now,
    )
    analysis.extracted_features = [feat]
    fake_db.analyses[analysis.analysis_id] = analysis

    def _override_db():
        with fake_db.lock:
            yield fake_db

    app.dependency_overrides[get_db] = _override_db
    t_owner, _ = create_access_token(owner.user_id, "user")
    t_other, _ = create_access_token(other.user_id, "user")
    t_admin, _ = create_access_token(admin.user_id, "admin")

    with TestClient(app) as client:
        yield {
            "client": client,
            "inv_id": str(inv.invention_id),
            "h_owner": {"Authorization": f"Bearer {t_owner}"},
            "h_other": {"Authorization": f"Bearer {t_other}"},
            "h_admin": {"Authorization": f"Bearer {t_admin}"},
        }
    app.dependency_overrides.clear()


def test_discovery_endpoints_require_auth_and_enforce_ownership(m5_client) -> None:
    client = m5_client["client"]
    inv_id = m5_client["inv_id"]

    assert client.post(f"/api/v1/inventions/{inv_id}/discover").status_code == 401
    assert client.get(f"/api/v1/inventions/{inv_id}/sources").status_code == 401
    assert client.get(f"/api/v1/inventions/{inv_id}/search-runs").status_code == 401

    assert (
        client.post(f"/api/v1/inventions/{inv_id}/discover", headers=m5_client["h_other"]).status_code
        == 403
    )
    assert (
        client.get(f"/api/v1/inventions/{inv_id}/sources", headers=m5_client["h_other"]).status_code
        == 403
    )


def test_discovery_partial_failure_ranking_and_source_retrieval(m5_client) -> None:
    client = m5_client["client"]
    inv_id = m5_client["inv_id"]
    h_owner = m5_client["h_owner"]
    h_other = m5_client["h_other"]
    h_admin = m5_client["h_admin"]

    mocked_cand = NormalizedSourceCandidate(
        source_provider="openalex",
        source_type="research_paper",
        title="Capacitive Soil Moisture Probe with LoRaWAN Telemetry",
        abstract="Dual-frequency capacitive soil sensing coupled to solar LoRaWAN telemetry.",
        authors=["E. Researcher"],
        publication_date="2023-07-01",
        doi="10.1000/soil.99",
        external_id="https://openalex.org/W999",
        publication_number="10.1000/soil.99",
        original_url="https://example.org/soil99",
        is_demo_data=False,
    )
    mocked_outcomes = [
        ProviderSearchOutcome(
            provider_key="openalex",
            query_used="capacitive soil moisture lorawan",
            status="success",
            results=[mocked_cand],
            duration_ms=45,
        ),
        ProviderSearchOutcome(
            provider_key="arxiv",
            query_used="all:soil AND all:lorawan",
            status="timeout",
            results=[],
            error_detail="arXiv request timed out.",
            duration_ms=12000,
        ),
    ]

    with patch(
        "app.services.discovery_service.execute_discovery_search",
        new=AsyncMock(return_value=(mocked_outcomes, [mocked_cand])),
    ):
        res = client.post(
            f"/api/v1/inventions/{inv_id}/discover",
            headers=h_owner,
            json={"providers": ["openalex", "arxiv"]},
        )

    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "completed_with_warnings"
    assert body["total_sources_found"] == 1
    assert any("arxiv" in w for w in body["warnings"])
    assert "NOT establish legal novelty" in body["legal_disclaimer"]
    assert body["results"][0]["source"]["title"] == mocked_cand.title
    assert "Not a Legal Novelty" in body["results"][0]["score_label"]
    assert len(body["results"][0]["matched_features"]) >= 1

    run_id = body["search_run_id"]
    source_id = body["results"][0]["source"]["source_id"]

    # Retrieve sources, search-runs, single search-run, single source
    assert client.get(f"/api/v1/inventions/{inv_id}/sources", headers=h_owner).json()["total"] == 1
    assert client.get(f"/api/v1/inventions/{inv_id}/search-runs", headers=h_owner).json()["total"] == 1
    assert client.get(f"/api/v1/search-runs/{run_id}", headers=h_owner).status_code == 200
    assert client.get(f"/api/v1/sources/{source_id}", headers=h_owner).status_code == 200
    assert client.get(f"/api/v1/sources/{source_id}", headers=h_admin).status_code == 200

    # Non-owner blocked with 403
    assert client.get(f"/api/v1/search-runs/{run_id}", headers=h_other).status_code == 403
    assert client.get(f"/api/v1/sources/{source_id}", headers=h_other).status_code == 403
