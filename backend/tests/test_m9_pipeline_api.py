"""Comprehensive API, orchestration, recovery, and security tests for M9.1 Unified Async Analysis Pipeline."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from unittest.mock import patch

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api.v1.analyses import get_pipeline_session_factory
from app.core.config import Settings
from app.core.database import get_db
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.analysis import (
    Analysis,
    Comparison,
    DocumentationGap,
    ExtractedFeature,
    Recommendation,
    Report,
    SourceDocument,
)
from app.models.invention import Document, Invention
from app.models.system import AnalysisSourceRun, InventionSearchRun, InventionSourceMatch, SystemLog
from app.models.user import User
from app.schemas.analysis import PipelineStartRequest
from app.services import analysis_orchestrator, report_service
from app.services.ai.base import AIProviderError
from app.services.search.base import BaseSearchProvider, ProviderSearchOutcome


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


class _InMemoryPipelineSession:
    """Thread-safe unit-test double covering M3-M7 + M9.1 pipeline persistence (NOT SQLite)."""

    def __init__(self) -> None:
        self.users: dict[uuid.UUID, User] = {}
        self.inventions: dict[uuid.UUID, Invention] = {}
        self.documents: dict[uuid.UUID, Document] = {}
        self.analyses: dict[uuid.UUID, Analysis] = {}
        self.features: dict[uuid.UUID, ExtractedFeature] = {}
        self.search_runs: dict[uuid.UUID, InventionSearchRun] = {}
        self.provider_runs: dict[uuid.UUID, AnalysisSourceRun] = {}
        self.source_docs: dict[uuid.UUID, SourceDocument] = {}
        self.source_matches: dict[uuid.UUID, InventionSourceMatch] = {}
        self.comparisons: dict[uuid.UUID, Comparison] = {}
        self.gaps: dict[uuid.UUID, DocumentationGap] = {}
        self.recommendations: dict[uuid.UUID, Recommendation] = {}
        self.reports: dict[uuid.UUID, Report] = {}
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
                if obj.updated_at is None:
                    obj.updated_at = now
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
            elif isinstance(obj, InventionSearchRun):
                if obj.search_run_id is None:
                    obj.search_run_id = uuid.uuid4()
                if obj.created_at is None:
                    obj.created_at = now
                if obj.provider_runs is None:
                    obj.provider_runs = []
                if obj.source_matches is None:
                    obj.source_matches = []
                obj.invention = self.inventions.get(obj.invention_id)
                self.search_runs[obj.search_run_id] = obj
            elif isinstance(obj, AnalysisSourceRun):
                if obj.run_id is None:
                    obj.run_id = uuid.uuid4()
                self.provider_runs[obj.run_id] = obj
            elif isinstance(obj, SourceDocument):
                if obj.source_id is None:
                    obj.source_id = uuid.uuid4()
                if obj.retrieved_at is None:
                    obj.retrieved_at = now
                self.source_docs[obj.source_id] = obj
            elif isinstance(obj, InventionSourceMatch):
                if obj.match_id is None:
                    obj.match_id = uuid.uuid4()
                if hasattr(obj, "created_at") and obj.created_at is None:
                    obj.created_at = now
                self.source_matches[obj.match_id] = obj
            elif isinstance(obj, Comparison):
                if obj.comparison_id is None:
                    obj.comparison_id = uuid.uuid4()
                if obj.created_at is None:
                    obj.created_at = now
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
            elif isinstance(obj, Report):
                if obj.report_id is None:
                    obj.report_id = uuid.uuid4()
                if obj.generated_at is None:
                    obj.generated_at = now
                self.reports[obj.report_id] = obj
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

    def refresh(self, obj: Any) -> None:
        if isinstance(obj, Analysis):
            obj.invention = self.inventions.get(obj.invention_id)

    def close(self) -> None:
        pass

    def execute(self, stmt: Any) -> _FakeResult:
        compiled = stmt.compile()
        params = compiled.params
        sql_text = str(compiled)

        if sql_text.startswith("DELETE FROM recommendations"):
            inv_id = next((v for k, v in params.items() if k.startswith("invention_id")), None)
            if inv_id is not None:
                self.recommendations = {
                    k: v for k, v in self.recommendations.items() if v.invention_id != inv_id
                }
            return _FakeResult()

        if sql_text.startswith("DELETE FROM documentation_gaps"):
            inv_id = next((v for k, v in params.items() if k.startswith("invention_id")), None)
            if inv_id is not None:
                self.gaps = {k: v for k, v in self.gaps.items() if v.invention_id != inv_id}
            return _FakeResult()

        if "FROM users" in sql_text:
            uid = next((v for k, v in params.items() if k.startswith("user_id")), None)
            return _FakeResult(scalar=self.users.get(uid))

        if "FROM inventions" in sql_text and "FROM analyses" not in sql_text:
            inv_id = next((v for k, v in params.items() if k.startswith("invention_id")), None)
            return _FakeResult(scalar=self.inventions.get(inv_id))

        if "FROM analyses" in sql_text:
            # Direct lookup by analysis_id = ...
            if "analyses.analysis_id =" in sql_text:
                aid = next((v for k, v in params.items() if k.startswith("analysis_id")), None)
                row = self.analyses.get(aid)
                if row is not None and row.invention is None:
                    row.invention = self.inventions.get(row.invention_id)
                return _FakeResult(scalar=row)

            rows = list(self.analyses.values())
            for r in rows:
                if r.invention is None:
                    r.invention = self.inventions.get(r.invention_id)

            if "analyses.analysis_id !=" in sql_text:
                excluded = {
                    v
                    for k, v in params.items()
                    if k.startswith("analysis_id") and isinstance(v, uuid.UUID)
                }
                rows = [r for r in rows if r.analysis_id not in excluded]

            inv_ids = [
                v
                for k, v in params.items()
                if k.startswith("invention_id") and isinstance(v, uuid.UUID)
            ]
            if inv_ids:
                rows = [r for r in rows if r.invention_id in inv_ids]

            uid_vals = [
                v
                for k, v in params.items()
                if k.startswith("user_id") and isinstance(v, uuid.UUID)
            ]
            if uid_vals:
                rows = [r for r in rows if r.invention and r.invention.user_id in uid_vals]

            exec_modes = [v for k, v in params.items() if k.startswith("execution_mode")]
            if exec_modes:
                rows = [r for r in rows if r.execution_mode in exec_modes]

            status_vals: list[str] = []
            for k, v in params.items():
                if k.startswith("status"):
                    if isinstance(v, (list, tuple, set)):
                        status_vals.extend(str(x) for x in v)
                    elif v is not None:
                        status_vals.append(str(v))
            if status_vals:
                rows = [r for r in rows if r.status in status_vals]

            rows.sort(key=lambda r: r.created_at, reverse=True)
            if "LIMIT " in sql_text and "ORDER BY" in sql_text:
                return _FakeResult(scalar=rows[0] if rows else None)
            return _FakeResult(items=rows)

        if "FROM invention_search_runs" in sql_text:
            if "invention_search_runs.search_run_id =" in sql_text:
                rid = next((v for k, v in params.items() if k.startswith("search_run_id")), None)
                row = self.search_runs.get(rid)
                inv_id = next((v for k, v in params.items() if k.startswith("invention_id")), None)
                if row is not None and inv_id is not None and row.invention_id != inv_id:
                    return _FakeResult(scalar=None)
                return _FakeResult(scalar=row)

            inv_id = next((v for k, v in params.items() if k.startswith("invention_id")), None)
            rows = [r for r in self.search_runs.values() if inv_id is None or r.invention_id == inv_id]
            rows.sort(key=lambda r: r.created_at, reverse=True)
            if "LIMIT " in sql_text:
                return _FakeResult(scalar=rows[0] if rows else None)
            return _FakeResult(items=rows)

        if "FROM source_documents" in sql_text:
            provider = params.get("source_provider_1")
            ext_id = params.get("external_id_1")
            doi = params.get("doi_1")
            for doc in self.source_docs.values():
                if provider and ext_id and doc.source_provider == provider and doc.external_id == ext_id:
                    return _FakeResult(scalar=doc)
                if doi and doc.doi == doi:
                    return _FakeResult(scalar=doc)
            return _FakeResult(scalar=None)

        if "FROM comparisons" in sql_text:
            inv_id = next((v for k, v in params.items() if k.startswith("invention_id")), None)
            sig = next((v for k, v in params.items() if k.startswith("input_signature")), None)
            rows = [
                c
                for c in self.comparisons.values()
                if (inv_id is None or c.invention_id == inv_id)
                and (sig is None or c.input_signature == sig)
            ]
            rows.sort(key=lambda c: c.rank_order)
            return _FakeResult(items=rows)

        if "FROM documentation_gaps" in sql_text:
            inv_id = next((v for k, v in params.items() if k.startswith("invention_id")), None)
            rows = [g for g in self.gaps.values() if inv_id is None or g.invention_id == inv_id]
            return _FakeResult(items=rows)

        if "FROM recommendations" in sql_text:
            inv_id = next((v for k, v in params.items() if k.startswith("invention_id")), None)
            rows = [r for r in self.recommendations.values() if inv_id is None or r.invention_id == inv_id]
            return _FakeResult(items=rows)

        if "FROM reports" in sql_text:
            inv_id = next((v for k, v in params.items() if k.startswith("invention_id")), None)
            rows = [r for r in self.reports.values() if inv_id is None or r.invention_id == inv_id]
            rows.sort(key=lambda r: r.generated_at, reverse=True)
            return _FakeResult(items=rows)

        return _FakeResult()


def _seed_pipeline_fixture(db: _InMemoryPipelineSession) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    owner = User(
        user_id=uuid.uuid4(),
        name="Pipeline Owner",
        email="pipe_owner@example.com",
        password_hash=hash_password("Pass123!"),
        role="user",
        user_category="inventor",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    other = User(
        user_id=uuid.uuid4(),
        name="Other User",
        email="pipe_other@example.com",
        password_hash=hash_password("Pass123!"),
        role="user",
        user_category="student",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    admin = User(
        user_id=uuid.uuid4(),
        name="Pipeline Admin",
        email="pipe_admin@example.com",
        password_hash=hash_password("AdminPass123!"),
        role="admin",
        user_category="researcher",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db.users = {owner.user_id: owner, other.user_id: other, admin.user_id: admin}

    inv = Invention(
        invention_id=uuid.uuid4(),
        user_id=owner.user_id,
        title="Adaptive Solar MPPT Battery Controller",
        technical_field="Power Electronics",
        problem_statement="Conventional solar charge controllers lose efficiency during partial cloud shading.",
        proposed_solution=(
            "A microcontroller executes an adaptive perturb-and-observe MPPT control loop "
            "using high-frequency current sensors and synchronous buck DC-DC conversion."
        ),
        description=(
            "An embedded DC-DC buck converter monitors PV panel voltage and current every 20 ms "
            "and adjusts duty cycle dynamically to track maximum power point while protecting lithium cells."
        ),
        key_features=[
            "20 ms dynamic MPPT sampling controller",
            "Synchronous buck converter with temperature-compensated lithium charging",
        ],
        keywords=["solar mppt", "buck converter", "lithium battery controller"],
        status="submitted",
        created_at=now,
        updated_at=now,
    )
    other_inv = Invention(
        invention_id=uuid.uuid4(),
        user_id=other.user_id,
        title="Other User Private Invention",
        technical_field="Chemistry",
        problem_statement="Other problem description exceeding twenty characters.",
        proposed_solution="Other solution description exceeding twenty characters.",
        status="submitted",
        created_at=now,
        updated_at=now,
    )
    doc = Document(
        document_id=uuid.uuid4(),
        invention_id=inv.invention_id,
        file_name="mppt_notes.txt",
        file_type="txt",
        mime_type="text/plain",
        file_size_bytes=120,
        sha256_checksum="a" * 64,
        storage_key=f"{uuid.uuid4().hex}.txt",
        extraction_status="completed",
        extraction_method="txt",
        extracted_text="Synchronous buck converter includes overcurrent trip protection at 15A.",
        uploaded_at=now,
    )
    inv.documents = [doc]
    db.documents[doc.document_id] = doc
    db.inventions[inv.invention_id] = inv
    db.inventions[other_inv.invention_id] = other_inv

    return {
        "owner": owner,
        "other": other,
        "admin": admin,
        "inv": inv,
        "other_inv": other_inv,
        "owner_headers": {"Authorization": f"Bearer {create_access_token(owner.user_id, 'user')[0]}"},
        "other_headers": {"Authorization": f"Bearer {create_access_token(other.user_id, 'user')[0]}"},
        "admin_headers": {"Authorization": f"Bearer {create_access_token(admin.user_id, 'admin')[0]}"},
    }


def _offline_settings(tmp_path: Path) -> Settings:
    """Offline settings running deterministic M4 + local Demo Corpus discovery cleanly."""
    return Settings(
        database_url="postgresql+psycopg://u:p@127.0.0.1:5432/db",
        llm_provider="mock",
        enable_openalex=False,
        enable_crossref=False,
        enable_arxiv=False,
        enable_demo_patent_corpus=True,
        enable_patentsview=False,
        report_dir=str(tmp_path / "pipeline_reports"),
        pipeline_stale_timeout_seconds=120,
    )


def test_m9_pipeline_full_execution_with_pdf_and_status_and_history(tmp_path: Path) -> None:
    db = _InMemoryPipelineSession()
    fx = _seed_pipeline_fixture(db)
    cfg = _offline_settings(tmp_path)

    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_pipeline_session_factory] = lambda: (lambda: db)
    try:
        with (
            patch.object(analysis_orchestrator, "get_settings", return_value=cfg),
            patch.object(report_service, "get_settings", return_value=cfg),
            patch("app.services.discovery_service.get_settings", return_value=cfg),
            patch("app.services.comparison_service.get_settings", return_value=cfg),
            patch("app.services.analysis_service.get_settings", return_value=cfg),
        ):
            client = TestClient(app)

            # Unauthenticated checks -> 401 across all 4 endpoints
            dummy_id = uuid.uuid4()
            assert (
                client.post(
                    "/api/v1/analyses",
                    json={"invention_id": str(fx["inv"].invention_id)},
                ).status_code
                == 401
            )
            assert client.get("/api/v1/analyses").status_code == 401
            assert client.get(f"/api/v1/analyses/{dummy_id}/status").status_code == 401
            assert client.post(f"/api/v1/analyses/{dummy_id}/retry").status_code == 401

            # Start full pipeline (with PDF report)
            start_resp = client.post(
                "/api/v1/analyses",
                headers=fx["owner_headers"],
                json={"invention_id": str(fx["inv"].invention_id), "generate_report": True},
            )
            assert start_resp.status_code == 202
            started_body = start_resp.json()
            aid = started_body["analysis_id"]
            assert started_body["status"] == "queued"
            assert started_body["current_stage"] == "queued"
            assert started_body["progress_percent"] == 0
            assert started_body["generate_report"] is True

            # Verify final status via GET /analyses/{id}/status
            status_resp = client.get(f"/api/v1/analyses/{aid}/status", headers=fx["owner_headers"])
            assert status_resp.status_code == 200
            st = status_resp.json()
            assert st["status"] in ("completed", "completed_with_warnings")
            assert st["current_stage"] == "completed"
            assert st["progress_percent"] == 100
            assert st["completed_stages"] == [
                "validating_documents",
                "extracting_features",
                "discovering_prior_art",
                "comparing_results",
                "generating_report",
                "completed",
            ]
            assert st["error_message"] is None
            assert st["started_at"] is not None
            assert st["completed_at"] is not None
            assert st["updated_at"] is not None
            assert len(db.reports) == 1
            assert "secret_key" not in status_resp.text and "password" not in status_resp.text.lower()

            # Ownership checks -> other user gets 403 on status, retry, and start
            assert client.get(f"/api/v1/analyses/{aid}/status", headers=fx["other_headers"]).status_code == 403
            assert client.post(f"/api/v1/analyses/{aid}/retry", headers=fx["other_headers"]).status_code == 403
            assert (
                client.post(
                    "/api/v1/analyses",
                    headers=fx["other_headers"],
                    json={"invention_id": str(fx["inv"].invention_id)},
                ).status_code
                == 403
            )
            assert client.get(f"/api/v1/analyses/{uuid.uuid4()}/status", headers=fx["owner_headers"]).status_code == 404

            # History scoping: owner sees 1, other user sees 0, other cannot query all_users=true
            hist_owner = client.get("/api/v1/analyses?limit=10&offset=0", headers=fx["owner_headers"])
            assert hist_owner.status_code == 200
            assert hist_owner.json()["total"] == 1
            assert hist_owner.json()["items"][0]["invention_title"] == fx["inv"].title

            hist_other = client.get("/api/v1/analyses", headers=fx["other_headers"])
            assert hist_other.status_code == 200 and hist_other.json()["total"] == 0
            assert client.get("/api/v1/analyses?all_users=true", headers=fx["other_headers"]).status_code == 403
            hist_admin = client.get("/api/v1/analyses?all_users=true", headers=fx["admin_headers"])
            assert hist_admin.status_code == 200 and hist_admin.json()["total"] == 1

            # Existing M4 detail/features endpoints still work seamlessly for pipeline analysis
            m4_detail = client.get(f"/api/v1/analyses/{aid}", headers=fx["owner_headers"])
            assert m4_detail.status_code == 200 and len(m4_detail.json()["extracted_features"]) >= 1

            # Completed execution cannot be retried -> 409 RETRY_NOT_ELIGIBLE
            inelig = client.post(f"/api/v1/analyses/{aid}/retry", headers=fx["owner_headers"])
            assert inelig.status_code == 409
            assert inelig.json()["error"]["code"] == "RETRY_NOT_ELIGIBLE"
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_m9_stage_order_monotonic_progress_and_without_pdf(tmp_path: Path) -> None:
    db = _InMemoryPipelineSession()
    fx = _seed_pipeline_fixture(db)
    cfg = _offline_settings(tmp_path)

    started = analysis_orchestrator.AnalysisOrchestrator.start_pipeline(
        db=db,  # type: ignore[arg-type]
        current_user=fx["owner"],
        payload=PipelineStartRequest(invention_id=fx["inv"].invention_id, generate_report=False),
        settings=cfg,
    )
    observed_transitions: list[tuple[str, int]] = []
    final = await analysis_orchestrator.AnalysisOrchestrator.execute_pipeline(
        db=db,  # type: ignore[arg-type]
        analysis_id=started.analysis_id,
        actor_user_id=fx["owner"].user_id,
        settings=cfg,
        on_stage_transition=lambda stage, pct: observed_transitions.append((stage, pct)),
    )
    assert final is not None
    assert observed_transitions == [
        ("validating_documents", 10),
        ("extracting_features", 30),
        ("discovering_prior_art", 50),
        ("comparing_results", 75),
        ("completed", 100),
    ]
    assert final.generate_report is False
    assert final.completed_stages == [
        "validating_documents",
        "extracting_features",
        "discovering_prior_art",
        "comparing_results",
        "completed",
    ]
    assert final.stage_results["generating_report"]["status"] == "skipped"
    assert len(db.reports) == 0


@pytest.mark.asyncio
async def test_m9_optional_provider_failure_records_warnings_and_continues(tmp_path: Path) -> None:
    class _FailingOptionalProvider(BaseSearchProvider):
        provider_key = "openalex"

        async def search(self, queries, max_results: int = 8) -> ProviderSearchOutcome:
            return ProviderSearchOutcome(
                provider_key=self.provider_key,
                query_used=queries.primary_query,
                status="timeout",
                results=[],
                error_detail="Simulated OpenAlex timeout",
                duration_ms=15,
            )

    from app.services.search.arxiv import ArxivSearchProvider
    from app.services.search.crossref import CrossrefSearchProvider
    from app.services.search.demo_patents import DemoPatentCorpusProvider

    db = _InMemoryPipelineSession()
    fx = _seed_pipeline_fixture(db)
    cfg = Settings(
        database_url="postgresql+psycopg://u:p@127.0.0.1:5432/db",
        llm_provider="mock",
        enable_openalex=True,
        enable_crossref=False,
        enable_arxiv=False,
        enable_demo_patent_corpus=True,
        enable_patentsview=False,
        report_dir=str(tmp_path / "pipeline_reports"),
        pipeline_stale_timeout_seconds=120,
    )

    started = analysis_orchestrator.AnalysisOrchestrator.start_pipeline(
        db=db,  # type: ignore[arg-type]
        current_user=fx["owner"],
        payload=PipelineStartRequest(invention_id=fx["inv"].invention_id, generate_report=False),
        settings=cfg,
    )

    with patch(
        "app.services.search.manager.build_default_providers",
        return_value={
            "openalex": _FailingOptionalProvider(),
            "crossref": CrossrefSearchProvider(settings=cfg),
            "arxiv": ArxivSearchProvider(settings=cfg),
            "demo_patent_corpus": DemoPatentCorpusProvider(settings=cfg),
        },
    ):
        res = await analysis_orchestrator.AnalysisOrchestrator.execute_pipeline(
            db=db,  # type: ignore[arg-type]
            analysis_id=started.analysis_id,
            actor_user_id=fx["owner"].user_id,
            settings=cfg,
        )

    assert res is not None
    assert res.status == "completed_with_warnings"
    assert res.progress_percent == 100
    assert any("Simulated OpenAlex timeout" in w for w in res.warnings)


@pytest.mark.asyncio
async def test_m9_mandatory_failure_and_retry_resume_vs_restart(tmp_path: Path) -> None:
    db = _InMemoryPipelineSession()
    fx = _seed_pipeline_fixture(db)
    cfg = _offline_settings(tmp_path)

    # Start pipeline and force failure during discovering_prior_art (after M4 already succeeded!)
    started = analysis_orchestrator.AnalysisOrchestrator.start_pipeline(
        db=db,  # type: ignore[arg-type]
        current_user=fx["owner"],
        payload=PipelineStartRequest(invention_id=fx["inv"].invention_id, generate_report=False),
        settings=cfg,
    )

    with patch(
        "app.services.discovery_service.discover_prior_art",
        side_effect=RuntimeError("Upstream discovery crash"),
    ):
        failed_res = await analysis_orchestrator.AnalysisOrchestrator.execute_pipeline(
            db=db,  # type: ignore[arg-type]
            analysis_id=started.analysis_id,
            actor_user_id=fx["owner"].user_id,
            settings=cfg,
        )

    assert failed_res is not None
    assert failed_res.status == "failed"
    assert failed_res.current_stage == "discovering_prior_art"
    assert failed_res.completed_stages == ["validating_documents", "extracting_features"]
    assert failed_res.error_message is not None and "discovering_prior_art" in failed_res.error_message

    # Retry should RESUME from discovering_prior_art reusing M4 features & preserved history!
    retried = analysis_orchestrator.AnalysisOrchestrator.prepare_retry(
        db=db,  # type: ignore[arg-type]
        analysis_id=started.analysis_id,
        current_user=fx["owner"],
        settings=cfg,
    )
    assert retried.retry_mode == "resumed"
    assert retried.resumed_from_stage == "discovering_prior_art"
    assert retried.reused_stages == ["validating_documents", "extracting_features"]
    assert retried.previous_attempts_count == 1
    assert retried.progress_percent == 30

    completed_res = await analysis_orchestrator.AnalysisOrchestrator.execute_pipeline(
        db=db,  # type: ignore[arg-type]
        analysis_id=started.analysis_id,
        actor_user_id=fx["owner"].user_id,
        settings=cfg,
    )
    assert completed_res is not None
    assert completed_res.status in ("completed", "completed_with_warnings")
    assert completed_res.stage_results["extracting_features"]["reused_on_retry"] is True
    assert len(completed_res.stage_results["execution_history"]) == 1

    # Also verify early mandatory stage failure -> RESTARTED (not resumed)
    started2 = analysis_orchestrator.AnalysisOrchestrator.start_pipeline(
        db=db,  # type: ignore[arg-type]
        current_user=fx["owner"],
        payload=PipelineStartRequest(invention_id=fx["inv"].invention_id, generate_report=False),
        settings=cfg,
    )
    with patch(
        "app.services.analysis_service.run_feature_extraction_analysis",
        side_effect=AIProviderError("Simulated AI error", retryable=False),
    ):
        failed_early = await analysis_orchestrator.AnalysisOrchestrator.execute_pipeline(
            db=db,  # type: ignore[arg-type]
            analysis_id=started2.analysis_id,
            actor_user_id=fx["owner"].user_id,
            settings=cfg,
        )
    assert failed_early is not None and failed_early.status == "failed"

    retried_early = analysis_orchestrator.AnalysisOrchestrator.prepare_retry(
        db=db,  # type: ignore[arg-type]
        analysis_id=started2.analysis_id,
        current_user=fx["owner"],
        settings=cfg,
    )
    assert retried_early.retry_mode == "restarted"
    assert retried_early.resumed_from_stage == "validating_documents"
    assert retried_early.reused_stages == []
    assert retried_early.progress_percent == 0


def test_m9_duplicate_active_prevention_and_stale_job_recovery(tmp_path: Path) -> None:
    db = _InMemoryPipelineSession()
    fx = _seed_pipeline_fixture(db)
    cfg = _offline_settings(tmp_path)

    # Seed an active non-stale running pipeline directly
    now = datetime.now(timezone.utc)
    active_row = Analysis(
        analysis_id=uuid.uuid4(),
        invention_id=fx["inv"].invention_id,
        execution_mode="pipeline",
        status="processing",
        current_stage="discovering_prior_art",
        progress_percent=50,
        generate_report=True,
        completed_stages=["validating_documents", "extracting_features"],
        stage_results={},
        started_at=now,
        created_at=now,
        updated_at=now,
    )
    db.analyses[active_row.analysis_id] = active_row

    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_pipeline_session_factory] = lambda: (lambda: db)
    try:
        with patch.object(analysis_orchestrator, "get_settings", return_value=cfg):
            client = TestClient(app)

            # Duplicate active start rejected with 409 PIPELINE_ALREADY_ACTIVE
            dup = client.post(
                "/api/v1/analyses",
                headers=fx["owner_headers"],
                json={"invention_id": str(fx["inv"].invention_id)},
            )
            assert dup.status_code == 409
            assert dup.json()["error"]["code"] == "PIPELINE_ALREADY_ACTIVE"

            # Simulate worker crash leaving job stale past pipeline_stale_timeout_seconds
            stale_ts = now - timedelta(seconds=cfg.pipeline_stale_timeout_seconds + 60)
            active_row.started_at = stale_ts
            active_row.created_at = stale_ts
            active_row.updated_at = stale_ts

            # Status read recovers stale job safely -> 'failed' (eligible for retry or new run)
            st_resp = client.get(
                f"/api/v1/analyses/{active_row.analysis_id}/status",
                headers=fx["owner_headers"],
            )
            assert st_resp.status_code == 200
            st_data = st_resp.json()
            assert st_data["status"] == "failed"
            assert "stale job recovered" in st_data["error_message"].lower()

            # Now user can start a fresh pipeline cleanly (202 Accepted)
            with (
                patch.object(report_service, "get_settings", return_value=cfg),
                patch("app.services.discovery_service.get_settings", return_value=cfg),
                patch("app.services.comparison_service.get_settings", return_value=cfg),
                patch("app.services.analysis_service.get_settings", return_value=cfg),
            ):
                restarted = client.post(
                    "/api/v1/analyses",
                    headers=fx["owner_headers"],
                    json={"invention_id": str(fx["inv"].invention_id), "generate_report": False},
                )
                assert restarted.status_code == 202
    finally:
        app.dependency_overrides.clear()
