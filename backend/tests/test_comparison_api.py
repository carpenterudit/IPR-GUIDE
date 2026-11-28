"""API tests for M6 comparison, gaps, recommendations, duplicate guard, and RBAC."""

from __future__ import annotations

import threading
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi.testclient import TestClient

from app.core.database import get_db
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.analysis import (
    Analysis,
    Comparison,
    DocumentationGap,
    ExtractedFeature,
    Recommendation,
    SourceDocument,
)
from app.models.invention import Invention
from app.models.system import InventionSearchRun, InventionSourceMatch, SystemLog
from app.models.user import User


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


class _InMemoryComparisonSession:
    """Thread-safe unit-test double for M6 comparison/gap/recommendation APIs (NOT SQLite)."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.users: dict[uuid.UUID, User] = {}
        self.inventions: dict[uuid.UUID, Invention] = {}
        self.analyses: dict[uuid.UUID, Analysis] = {}
        self.sources: dict[uuid.UUID, SourceDocument] = {}
        self.search_runs: dict[uuid.UUID, InventionSearchRun] = {}
        self.matches: dict[uuid.UUID, InventionSourceMatch] = {}
        self.comparisons: dict[uuid.UUID, Comparison] = {}
        self.gaps: dict[uuid.UUID, DocumentationGap] = {}
        self.recommendations: dict[uuid.UUID, Recommendation] = {}
        self.logs: list[SystemLog] = []
        self._pending: list[Any] = []
        self._deleted_inv_gaps: set[uuid.UUID] = set()
        self._deleted_inv_recs: set[uuid.UUID] = set()

    def add(self, obj: Any) -> None:
        self._pending.append(obj)

    def flush(self) -> None:
        now = datetime.now(timezone.utc)
        for inv_id in self._deleted_inv_recs:
            self.recommendations = {
                k: v for k, v in self.recommendations.items() if v.invention_id != inv_id
            }
        self._deleted_inv_recs.clear()

        for inv_id in self._deleted_inv_gaps:
            self.gaps = {
                k: v for k, v in self.gaps.items() if v.invention_id != inv_id
            }
        self._deleted_inv_gaps.clear()

        for obj in list(self._pending):
            if isinstance(obj, Comparison):
                if obj.comparison_id is None:
                    obj.comparison_id = uuid.uuid4()
                if obj.created_at is None:
                    obj.created_at = now
                obj.invention = self.inventions.get(obj.invention_id)
                if obj.source_document is None:
                    obj.source_document = self.sources.get(obj.source_id)
                self.comparisons[obj.comparison_id] = obj
            elif isinstance(obj, DocumentationGap):
                if obj.gap_id is None:
                    obj.gap_id = uuid.uuid4()
                if obj.created_at is None:
                    obj.created_at = now
                self.gaps[obj.gap_id] = obj
            elif isinstance(obj, Recommendation):
                if obj.recommendation_id is None:
                    obj.recommendation_id = uuid.uuid4()
                if obj.created_at is None:
                    obj.created_at = now
                self.recommendations[obj.recommendation_id] = obj
            elif isinstance(obj, SystemLog):
                if obj.log_id is None:
                    obj.log_id = uuid.uuid4()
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

        if sql_text.startswith("DELETE FROM recommendations"):
            inv_id = next(v for k, v in params.items() if k.startswith("invention_id"))
            self._deleted_inv_recs.add(inv_id)
            return _FakeResult()

        if sql_text.startswith("DELETE FROM documentation_gaps"):
            inv_id = next(v for k, v in params.items() if k.startswith("invention_id"))
            self._deleted_inv_gaps.add(inv_id)
            return _FakeResult()

        if "FROM users" in sql_text:
            for k, v in params.items():
                if k.startswith("user_id"):
                    return _FakeResult(scalar=self.users.get(v))

        if "FROM inventions" in sql_text:
            for k, v in params.items():
                if k.startswith("invention_id"):
                    return _FakeResult(scalar=self.inventions.get(v))

        if "FROM analyses" in sql_text:
            inv_id = params.get("invention_id_1")
            rows = [
                a
                for a in self.analyses.values()
                if a.invention_id == inv_id and a.status == "completed"
            ]
            rows.sort(key=lambda r: r.created_at, reverse=True)
            return _FakeResult(scalar=rows[0] if rows else None)

        if "FROM invention_search_runs" in sql_text:
            inv_id = next(v for k, v in params.items() if k.startswith("invention_id"))
            rows = [r for r in self.search_runs.values() if r.invention_id == inv_id]
            rows.sort(key=lambda r: r.created_at, reverse=True)
            return _FakeResult(scalar=rows[0] if rows else None)

        if "FROM comparisons" in sql_text:
            if "comparisons.comparison_id =" in sql_text:
                cid = next(v for k, v in params.items() if k.startswith("comparison_id"))
                return _FakeResult(scalar=self.comparisons.get(cid))
            inv_id = next(v for k, v in params.items() if k.startswith("invention_id"))
            sig = next((v for k, v in params.items() if k.startswith("input_signature")), None)
            rows = [
                c
                for c in self.comparisons.values()
                if c.invention_id == inv_id and (sig is None or c.input_signature == sig)
            ]
            rows.sort(key=lambda r: (r.rank_order,))
            return _FakeResult(items=rows)

        if "FROM documentation_gaps" in sql_text:
            inv_id = next(v for k, v in params.items() if k.startswith("invention_id"))
            rows = [g for g in self.gaps.values() if g.invention_id == inv_id]
            return _FakeResult(items=rows)

        if "FROM recommendations" in sql_text:
            inv_id = next(v for k, v in params.items() if k.startswith("invention_id"))
            rows = [r for r in self.recommendations.values() if r.invention_id == inv_id]
            return _FakeResult(items=rows)

        return _FakeResult()


def _seed_m6_fixture(db: _InMemoryComparisonSession) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    owner = User(
        user_id=uuid.uuid4(),
        name="Owner User",
        email="owner_m6@example.com",
        password_hash=hash_password("StrongPass123!"),
        role="user",
        user_category="inventor",
        is_active=True,
    )
    other = User(
        user_id=uuid.uuid4(),
        name="Other User",
        email="other_m6@example.com",
        password_hash=hash_password("StrongPass123!"),
        role="user",
        user_category="student",
        is_active=True,
    )
    admin = User(
        user_id=uuid.uuid4(),
        name="Admin User",
        email="admin_m6@example.com",
        password_hash=hash_password("StrongPass123!"),
        role="admin",
        user_category="researcher",
        is_active=True,
    )
    db.users = {owner.user_id: owner, other.user_id: other, admin.user_id: admin}

    inv = Invention(
        invention_id=uuid.uuid4(),
        user_id=owner.user_id,
        title="Modular Capacitive Soil Probe",
        technical_field="Agri-IoT",
        problem_statement="Saline soils corrode bare metal probes.",
        proposed_solution="Gold-plated capacitive electrodes with LoRaWAN duty-cycled telemetry.",
        description="Dielectric permittivity probe paired with low-power LoRaWAN node.",
        key_features=["Gold-plated capacitive electrodes", "Adaptive LoRaWAN sleep cycle"],
        keywords=["capacitive", "soil moisture", "lorawan"],
        status="submitted",
        documents=[],
        created_at=now,
        updated_at=now,
    )
    db.inventions[inv.invention_id] = inv

    analysis_id = uuid.uuid4()
    analysis = Analysis(
        analysis_id=analysis_id,
        invention_id=inv.invention_id,
        status="completed",
        current_stage="completed",
        progress_percent=100,
        search_keywords=["capacitive", "soil moisture", "lorawan"],
        structured_extraction={
            "technical_problem": inv.problem_statement,
            "proposed_solution": inv.proposed_solution,
            "working_mechanism": "Not explicitly detailed in submission.",
            "components_and_functions": [
                {"component_name": "Capacitive Probe", "function": "Measures soil permittivity"},
                {"component_name": "LoRaWAN Radio", "function": "Transmits data"},
            ],
            "component_relationships": [],
        },
        extracted_features=[
            ExtractedFeature(
                feature_id=uuid.uuid4(),
                analysis_id=analysis_id,
                feature_code="F1",
                feature_name="Capacitive Electrodes",
                feature_text="Gold-plated capacitive interdigitated soil probe",
                feature_type="core_feature",
                evidence_text="Gold-plated capacitive electrodes",
                confidence_score=0.9,
                extraction_method="deterministic",
                importance="high",
            ),
            ExtractedFeature(
                feature_id=uuid.uuid4(),
                analysis_id=analysis_id,
                feature_code="F2",
                feature_name="Adaptive LoRaWAN Telemetry",
                feature_text="LoRaWAN radio uses adaptive sleep duty cycle",
                feature_type="core_feature",
                evidence_text="Adaptive LoRaWAN sleep cycle",
                confidence_score=0.85,
                extraction_method="deterministic",
                importance="medium",
            ),
        ],
        created_at=now,
    )
    db.analyses[analysis_id] = analysis

    src1 = SourceDocument(
        source_id=uuid.uuid4(),
        source_provider="openalex",
        source_type="research_paper",
        external_id="W100",
        doi="10.1000/soil-1",
        title="Capacitive Soil Moisture Sensing Over LoRaWAN Networks",
        abstract="We evaluate gold-plated capacitive electrodes for low-power soil moisture sensing via LoRaWAN telemetry.",
        authors_or_assignees=["L. Chen"],
        publication_date="2024-03-01",
        source_url="https://openalex.org/W100",
        is_demo_data=False,
        retrieved_at=now,
    )
    src2 = SourceDocument(
        source_id=uuid.uuid4(),
        source_provider="demo_patent_corpus",
        source_type="patent",
        external_id="DEMO-PAT-009",
        publication_number="US-DEMO-900",
        title="Acoustic Subsurface Pipe Acoustic Leak Detector",
        abstract="Uses piezoelectric geophones attached to municipal water pipelines.",
        authors_or_assignees=["WaterTech"],
        publication_date="2022-01-10",
        source_url="https://patents.example/demo-900",
        is_demo_data=True,
        retrieved_at=now,
    )
    db.sources[src1.source_id] = src1
    db.sources[src2.source_id] = src2

    run_id = uuid.uuid4()
    match1 = InventionSourceMatch(
        match_id=uuid.uuid4(),
        search_run_id=run_id,
        invention_id=inv.invention_id,
        source_id=src1.source_id,
        rank_order=1,
        relevance_score=0.82,
        relevance_percent=82,
        relevance_band="High",
        score_explanation="Matched F1, F2",
        source_document=src1,
    )
    match2 = InventionSourceMatch(
        match_id=uuid.uuid4(),
        search_run_id=run_id,
        invention_id=inv.invention_id,
        source_id=src2.source_id,
        rank_order=2,
        relevance_score=0.10,
        relevance_percent=10,
        relevance_band="Low",
        score_explanation="Low keyword match",
        source_document=src2,
    )
    db.search_runs[run_id] = InventionSearchRun(
        search_run_id=run_id,
        invention_id=inv.invention_id,
        analysis_id=analysis_id,
        status="completed",
        total_sources_found=2,
        source_matches=[match1, match2],
        created_at=now,
    )

    return {
        "owner": owner,
        "other": other,
        "admin": admin,
        "invention": inv,
        "owner_token": create_access_token(owner.user_id, owner.role)[0],
        "other_token": create_access_token(other.user_id, other.role)[0],
        "admin_token": create_access_token(admin.user_id, admin.role)[0],
    }


def test_m6_auth_ownership_and_compare_duplicate_flow() -> None:
    db = _InMemoryComparisonSession()
    fx = _seed_m6_fixture(db)
    inv_id = str(fx["invention"].invention_id)
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)

        # Unauthenticated -> 401
        assert client.post(f"/api/v1/inventions/{inv_id}/compare").status_code == 401
        assert client.get(f"/api/v1/inventions/{inv_id}/comparisons").status_code == 401
        assert client.get(f"/api/v1/inventions/{inv_id}/gaps").status_code == 401
        assert client.get(f"/api/v1/inventions/{inv_id}/recommendations").status_code == 401

        # Non-owner -> 403
        other_headers = {"Authorization": f"Bearer {fx['other_token']}"}
        assert client.post(f"/api/v1/inventions/{inv_id}/compare", headers=other_headers).status_code == 403
        assert client.get(f"/api/v1/inventions/{inv_id}/gaps", headers=other_headers).status_code == 403

        # Owner triggers M6 comparison
        owner_headers = {"Authorization": f"Bearer {fx['owner_token']}"}
        resp = client.post(
            f"/api/v1/inventions/{inv_id}/compare",
            headers=owner_headers,
            json={"use_embeddings": False, "use_gemini": False},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["duplicate_reused"] is False
        assert data["comparison_method"] == "tfidf_cosine"
        assert "not a legal novelty" in data["score_disclaimer"].lower()
        assert len(data["comparisons"]) == 2
        assert data["comparisons"][0]["model_estimate_percent"] >= data["comparisons"][1]["model_estimate_percent"]
        assert len(data["comparisons"][0]["evidence_references"]) >= 1
        assert data["comparisons"][0]["evidence_references"][0]["verified"] is True
        assert len(data["gaps"]) >= 3
        assert len(data["recommendations"]) >= 3

        comp_id = data["comparisons"][0]["comparison_id"]

        # Duplicate call without force_rerun -> reuses existing rows
        dup_resp = client.post(
            f"/api/v1/inventions/{inv_id}/compare",
            headers=owner_headers,
            json={"use_embeddings": False, "use_gemini": False},
        )
        assert dup_resp.status_code == 200
        dup_data = dup_resp.json()
        assert dup_data["duplicate_reused"] is True
        assert dup_data["comparisons"][0]["comparison_id"] == comp_id

        # GET /comparisons/{comparison_id}: 403 for non-owner, 200 for owner & admin
        assert client.get(f"/api/v1/comparisons/{comp_id}", headers=other_headers).status_code == 403
        detail = client.get(f"/api/v1/comparisons/{comp_id}", headers=owner_headers)
        assert detail.status_code == 200
        assert detail.json()["invention_context"]["title"] == "Modular Capacitive Soil Probe"

        admin_headers = {"Authorization": f"Bearer {fx['admin_token']}"}
        assert client.get(f"/api/v1/comparisons/{comp_id}", headers=admin_headers).status_code == 200
        assert client.get(f"/api/v1/inventions/{inv_id}/comparisons", headers=owner_headers).status_code == 200
        assert client.get(f"/api/v1/inventions/{inv_id}/gaps", headers=owner_headers).status_code == 200
        assert client.get(f"/api/v1/inventions/{inv_id}/recommendations", headers=owner_headers).status_code == 200

        # force_rerun=true creates new history records rather than blocking
        rerun = client.post(
            f"/api/v1/inventions/{inv_id}/compare",
            headers=owner_headers,
            json={"force_rerun": True, "use_embeddings": False},
        )
        assert rerun.status_code == 200
        assert rerun.json()["duplicate_reused"] is False
        assert rerun.json()["comparisons"][0]["comparison_id"] != comp_id
        history = client.get(f"/api/v1/inventions/{inv_id}/comparisons", headers=owner_headers).json()
        assert history["total"] == 4
    finally:
        app.dependency_overrides.clear()


def test_m6_empty_sources_still_runs_gap_detection_cleanly() -> None:
    db = _InMemoryComparisonSession()
    now = datetime.now(timezone.utc)
    owner = User(
        user_id=uuid.uuid4(),
        name="Empty Source Owner",
        email="empty_src@example.com",
        password_hash=hash_password("StrongPass123!"),
        role="user",
        user_category="student",
        is_active=True,
    )
    inv = Invention(
        invention_id=uuid.uuid4(),
        user_id=owner.user_id,
        title="Thermal Pipe Insulation Sleeve",
        technical_field="Mechanical Engineering",
        problem_statement="Heat loss in steam lines.",
        proposed_solution="Aerogel wrap sleeve.",
        key_features=["Aerogel insulation"],
        keywords=["aerogel", "thermal"],
        status="draft",
        documents=[],
        created_at=now,
        updated_at=now,
    )
    db.users[owner.user_id] = owner
    db.inventions[inv.invention_id] = inv
    token, _ = create_access_token(owner.user_id, owner.role)

    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        resp = client.post(
            f"/api/v1/inventions/{inv.invention_id}/compare",
            headers={"Authorization": f"Bearer {token}"},
            json={"use_embeddings": False},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["comparisons"] == []
        assert any("no prior-art source" in w.lower() for w in body["warnings"])
        assert len(body["gaps"]) >= 2
        assert len(body["recommendations"]) >= 2
    finally:
        app.dependency_overrides.clear()
