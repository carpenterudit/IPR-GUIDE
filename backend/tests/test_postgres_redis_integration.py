"""Real PostgreSQL 16 + Redis 7 integration tests (marked BLOCKED/SKIPPED when services are offline)."""

from __future__ import annotations

import uuid

import pytest
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.core.database import check_postgres_connection
from app.models.user import AuthRateLimitEvent, User
from app.schemas.auth import RegisterRequest
from app.services import auth_service
from app.services.rate_limiter import PostgresSlidingWindowBackend, RedisSlidingWindowBackend
from tests.conftest import get_postgres_test_url


def _get_live_postgres_session():
    url = get_postgres_test_url()
    engine = create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 2})
    ok, state = check_postgres_connection(engine)
    if not ok:
        engine.dispose()
        pytest.skip(
            f"BLOCKED/NOT EXECUTED: Live PostgreSQL 16 server unavailable ({state}). "
            "Start PostgreSQL and run `alembic upgrade head`."
        )
    SessionFactory = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    return engine, SessionFactory()


def test_postgres_auth_persistence_rotation_and_reuse_integration() -> None:
    engine, db = _get_live_postgres_session()
    email = f"pg-int-{uuid.uuid4().hex[:8]}@example.com"
    try:
        resp, raw_rt1 = auth_service.register_user(
            db=db,
            payload=RegisterRequest(
                name="PG Integration",
                email=email,
                password="Password123",
            ),
            ip_address="127.0.0.1",
            user_agent="pytest-integration",
        )
        assert resp.access_token

        _, raw_rt2 = auth_service.refresh_session(
            db=db,
            raw_refresh_token=raw_rt1,
            ip_address="127.0.0.1",
            user_agent="pytest-integration",
        )
        assert raw_rt2 != raw_rt1

        # Reusing raw_rt1 must revoke the entire family in PostgreSQL
        with pytest.raises(Exception) as exc:
            auth_service.refresh_session(
                db=db,
                raw_refresh_token=raw_rt1,
                ip_address="127.0.0.1",
                user_agent="pytest-integration",
            )
        assert getattr(exc.value, "status_code", None) == 401
    finally:
        db.query(User).filter(User.email == email).delete()
        db.commit()
        db.close()
        engine.dispose()


def test_postgres_sliding_window_fallback_integration() -> None:
    engine, db = _get_live_postgres_session()
    scope_key = f"pg-ip-{uuid.uuid4().hex[:8]}"
    try:
        backend = PostgresSlidingWindowBackend()
        d1 = backend.check_and_record(db, "auth_login", "ip", scope_key, limit=2, window_seconds=60)
        d2 = backend.check_and_record(db, "auth_login", "ip", scope_key, limit=2, window_seconds=60)
        d3 = backend.check_and_record(db, "auth_login", "ip", scope_key, limit=2, window_seconds=60)
        assert d1.allowed is True
        assert d2.allowed is True
        assert d3.allowed is False
        assert d3.retry_after_seconds >= 1
    finally:
        db.query(AuthRateLimitEvent).filter(
            AuthRateLimitEvent.scope_key == scope_key
        ).delete()
        db.commit()
        db.close()
        engine.dispose()


@pytest.mark.asyncio
async def test_redis_sliding_window_live_integration() -> None:
    settings = get_settings()
    client = Redis.from_url(
        settings.redis_url,
        decode_responses=True,
        socket_connect_timeout=2.0,
        socket_timeout=2.0,
    )
    try:
        await client.ping()
    except (RedisError, OSError):
        await client.aclose()
        pytest.skip(
            "BLOCKED/NOT EXECUTED: Live Redis 7 server unavailable at REDIS_URL."
        )

    scope_key = f"redis-ip-{uuid.uuid4().hex[:8]}"
    try:
        backend = RedisSlidingWindowBackend()
        d1 = await backend.check_and_record(client, "auth_login", "ip", scope_key, limit=1, window_seconds=30)
        d2 = await backend.check_and_record(client, "auth_login", "ip", scope_key, limit=1, window_seconds=30)
        assert d1.allowed is True
        assert d2.allowed is False
        assert d2.retry_after_seconds >= 1
    finally:
        await client.delete(f"rl:auth:auth_login:ip:{scope_key}")
        await client.aclose()


def test_postgres_m3_invention_and_document_persistence_integration() -> None:
    from app.schemas.invention import InventionCreateRequest
    from app.services import invention_service

    engine, db = _get_live_postgres_session()
    email = f"pg-m3-{uuid.uuid4().hex[:8]}@example.com"
    try:
        _, _ = auth_service.register_user(
            db=db,
            payload=RegisterRequest(
                name="PG M3 Tester",
                email=email,
                password="Password123",
            ),
            ip_address="127.0.0.1",
            user_agent="pytest-integration",
        )
        user = db.query(User).filter(User.email == email).one()
        inv = invention_service.create_invention(
            db=db,
            current_user=user,
            payload=InventionCreateRequest(
                title="PostgreSQL Persistence Test Invention",
                technical_field="Software",
                problem_statement="Testing live PostgreSQL JSONB and document persistence.",
                keywords=["postgres", "alembic"],
                status="submitted",
            ),
        )
        assert inv.status == "submitted"
        doc = invention_service.upload_and_process_document(
            db=db,
            invention_id=inv.invention_id,
            current_user=user,
            original_filename="spec.txt",
            declared_mime="text/plain",
            content=b"PostgreSQL stored document extraction integration test payload.",
        )
        assert doc.extraction_status == "completed"
        assert len(doc.sha256_checksum) == 64

        invention_service.delete_or_archive_invention(
            db=db,
            invention_id=inv.invention_id,
            current_user=user,
            archive_only=False,
        )
    finally:
        db.query(User).filter(User.email == email).delete()
        db.commit()
        db.close()
        engine.dispose()


@pytest.mark.asyncio
async def test_postgres_m4_analysis_and_features_persistence_integration() -> None:
    from app.core.config import Settings
    from app.schemas.invention import InventionCreateRequest
    from app.services import analysis_service, invention_service

    engine, db = _get_live_postgres_session()
    email = f"pg-m4-{uuid.uuid4().hex[:8]}@example.com"
    try:
        _, _ = auth_service.register_user(
            db=db,
            payload=RegisterRequest(
                name="PG M4 Tester",
                email=email,
                password="Password123",
            ),
            ip_address="127.0.0.1",
            user_agent="pytest-integration",
        )
        user = db.query(User).filter(User.email == email).one()
        inv = invention_service.create_invention(
            db=db,
            current_user=user,
            payload=InventionCreateRequest(
                title="PostgreSQL M4 Feature Extraction Integration",
                technical_field="CleanTech",
                problem_statement="High energy loss in solar desalination membranes.",
                proposed_solution="Graphene oxide coated porous ceramic evaporator module.",
                key_features=["Graphene oxide coating", "Porous ceramic evaporator"],
                status="submitted",
            ),
        )
        analysis = await analysis_service.run_feature_extraction_analysis(
            db=db,
            invention_id=inv.invention_id,
            current_user=user,
            settings=Settings(llm_provider="mock"),
        )
        assert analysis.status == "completed"
        assert len(analysis.extracted_features) >= 2
    finally:
        db.query(User).filter(User.email == email).delete()
        db.commit()
        db.close()
        engine.dispose()


@pytest.mark.asyncio
async def test_postgres_m5_discovery_persistence_integration() -> None:
    from app.core.config import Settings
    from app.schemas.discovery import DiscoverPriorArtRequest
    from app.schemas.invention import InventionCreateRequest
    from app.services import discovery_service, invention_service

    engine, db = _get_live_postgres_session()
    email = f"pg-m5-{uuid.uuid4().hex[:8]}@example.com"
    try:
        _, _ = auth_service.register_user(
            db=db,
            payload=RegisterRequest(
                name="PG M5 Tester",
                email=email,
                password="Password123",
            ),
            ip_address="127.0.0.1",
            user_agent="pytest-integration",
        )
        user = db.query(User).filter(User.email == email).one()
        inv = invention_service.create_invention(
            db=db,
            current_user=user,
            payload=InventionCreateRequest(
                title="Dual-Frequency Capacitive Soil Moisture Probe",
                technical_field="AgriTech IoT",
                problem_statement="Soil salinity causes drift in irrigation sensors.",
                proposed_solution="Capacitive probe paired with LoRaWAN telemetry.",
                keywords=["soil moisture", "capacitive probe", "lorawan"],
                status="submitted",
            ),
        )
        run = await discovery_service.discover_prior_art(
            db=db,
            invention_id=inv.invention_id,
            current_user=user,
            payload=DiscoverPriorArtRequest(providers=["demo_patent_corpus"]),
            settings=Settings(enable_demo_patent_corpus=True),
        )
        assert run.status == "completed"
        assert run.total_sources_found >= 1
    finally:
        db.query(User).filter(User.email == email).delete()
        db.commit()
        db.close()
        engine.dispose()


@pytest.mark.asyncio
async def test_postgres_m6_comparison_and_gaps_persistence_integration() -> None:
    from app.core.config import Settings
    from app.schemas.comparison import CompareInventionRequest
    from app.schemas.discovery import DiscoverPriorArtRequest
    from app.schemas.invention import InventionCreateRequest
    from app.services import analysis_service, comparison_service, discovery_service, invention_service

    engine, db = _get_live_postgres_session()
    email = f"pg-m6-{uuid.uuid4().hex[:8]}@example.com"
    try:
        _, _ = auth_service.register_user(
            db=db,
            payload=RegisterRequest(
                name="PG M6 Tester",
                email=email,
                password="Password123",
            ),
            ip_address="127.0.0.1",
            user_agent="pytest-integration",
        )
        user = db.query(User).filter(User.email == email).one()
        inv = invention_service.create_invention(
            db=db,
            current_user=user,
            payload=InventionCreateRequest(
                title="Dual-Frequency Capacitive Soil Moisture Probe",
                technical_field="AgriTech IoT",
                problem_statement="Soil salinity causes drift in irrigation sensors.",
                proposed_solution="Capacitive probe paired with LoRaWAN telemetry.",
                keywords=["soil moisture", "capacitive probe", "lorawan"],
                status="submitted",
            ),
        )
        await analysis_service.run_feature_extraction_analysis(
            db=db,
            invention_id=inv.invention_id,
            current_user=user,
            settings=Settings(llm_provider="mock"),
        )
        await discovery_service.discover_prior_art(
            db=db,
            invention_id=inv.invention_id,
            current_user=user,
            payload=DiscoverPriorArtRequest(providers=["demo_patent_corpus"]),
            settings=Settings(enable_demo_patent_corpus=True),
        )
        res = await comparison_service.run_invention_comparison(
            db=db,
            invention_id=inv.invention_id,
            current_user=user,
            payload=CompareInventionRequest(use_embeddings=False, use_gemini=False),
            settings=Settings(embedding_provider="none"),
        )
        assert res.comparisons
        assert res.gaps
        assert res.recommendations
        listed = comparison_service.list_invention_comparisons(
            db=db, invention_id=inv.invention_id, current_user=user
        )
        assert listed.total == len(res.comparisons)
    finally:
        db.query(User).filter(User.email == email).delete()
        db.commit()
        db.close()
        engine.dispose()


def test_postgres_m7_report_persistence_and_download_integration(tmp_path) -> None:
    from app.core.config import Settings
    from app.schemas.invention import InventionCreateRequest
    from app.schemas.report import GenerateReportRequest
    from app.services import invention_service, report_service

    engine, db = _get_live_postgres_session()
    email = f"pg-m7-{uuid.uuid4().hex[:8]}@example.com"
    cfg = Settings(
        database_url=get_postgres_test_url(),
        report_dir=str(tmp_path / "pg_reports"),
    )
    try:
        _, _ = auth_service.register_user(
            db=db,
            payload=RegisterRequest(
                name="PG M7 Tester",
                email=email,
                password="Password123",
            ),
            ip_address="127.0.0.1",
            user_agent="pytest-integration",
        )
        user = db.query(User).filter(User.email == email).one()
        inv = invention_service.create_invention(
            db=db,
            current_user=user,
            payload=InventionCreateRequest(
                title="PostgreSQL M7 PDF Report Test",
                technical_field="Software",
                problem_statement="Need auditable report storage.",
                proposed_solution="ReportLab Platypus dossier persisted in PostgreSQL.",
                status="submitted",
            ),
        )
        rep = report_service.generate_invention_report(
            db=db,
            invention_id=inv.invention_id,
            current_user=user,
            payload=GenerateReportRequest(),
            settings=cfg,
        )
        assert rep.generation_status == "completed"
        path, fname, mime = report_service.prepare_report_download(
            db=db, report_id=rep.report_id, current_user=user, settings=cfg
        )
        assert path.exists() and mime == "application/pdf"
    finally:
        db.query(User).filter(User.email == email).delete()
        db.commit()
        db.close()
        engine.dispose()


def test_postgres_m8_admin_learning_and_support_integration() -> None:
    from app.schemas.learning import UpdateLearningProgressRequest
    from app.schemas.support import CreateSupportTicketRequest
    from app.services import admin_service, learning_service, support_service

    engine, db = _get_live_postgres_session()
    email = f"pg-m8-{uuid.uuid4().hex[:8]}@example.com"
    try:
        _, _ = auth_service.register_user(
            db=db,
            payload=RegisterRequest(
                name="PG M8 Tester",
                email=email,
                password="Password123",
            ),
            ip_address="127.0.0.1",
            user_agent="pytest-integration",
        )
        user = db.query(User).filter(User.email == email).one()
        topics = learning_service.list_learning_topics(db=db, current_user=user)
        assert topics.total == 12
        prog = learning_service.upsert_learning_progress(
            db=db,
            current_user=user,
            payload=UpdateLearningProgressRequest(slug="patents", status="completed", progress_percent=100),
        )
        assert prog.status == "completed"
        ticket = support_service.create_support_ticket(
            db=db,
            current_user=user,
            payload=CreateSupportTicketRequest(
                subject="PostgreSQL M8 Support Ticket",
                description="Verifying live PostgreSQL persistence for tickets and replies.",
                category="Technical Issue",
                priority="medium",
            ),
        )
        assert ticket.status == "Open"
        listed = admin_service.list_users_for_admin(db=db, q=email)
        assert listed.total == 1
    finally:
        db.query(User).filter(User.email == email).delete()
        db.commit()
        db.close()
        engine.dispose()


@pytest.mark.asyncio
async def test_postgres_m9_pipeline_orchestration_integration(tmp_path) -> None:
    from app.core.config import Settings
    from app.schemas.analysis import PipelineStartRequest
    from app.schemas.invention import InventionCreateRequest
    from app.services import analysis_orchestrator, invention_service

    engine, db = _get_live_postgres_session()
    email = f"pg-m9-{uuid.uuid4().hex[:8]}@example.com"
    cfg = Settings(
        database_url=get_postgres_test_url(),
        llm_provider="mock",
        enable_openalex=False,
        enable_crossref=False,
        enable_arxiv=False,
        enable_demo_patent_corpus=True,
        enable_patentsview=False,
        report_dir=str(tmp_path / "pg_m9_reports"),
    )
    try:
        _, _ = auth_service.register_user(
            db=db,
            payload=RegisterRequest(
                name="PG M9 Pipeline Tester",
                email=email,
                password="Password123",
            ),
            ip_address="127.0.0.1",
            user_agent="pytest-integration",
        )
        user = db.query(User).filter(User.email == email).one()
        inv = invention_service.create_invention(
            db=db,
            current_user=user,
            payload=InventionCreateRequest(
                title="PostgreSQL M9 Unified Async Pipeline Test",
                technical_field="Embedded Systems",
                problem_statement="Multi-stage manual execution slows early-stage IP triage.",
                proposed_solution="Persist stage checkpoints in PostgreSQL across M4-M7.",
                status="submitted",
            ),
        )
        started = analysis_orchestrator.AnalysisOrchestrator.start_pipeline(
            db=db,
            current_user=user,
            payload=PipelineStartRequest(invention_id=inv.invention_id, generate_report=True),
            settings=cfg,
        )
        assert started.status == "queued"
        final = await analysis_orchestrator.AnalysisOrchestrator.execute_pipeline(
            db=db,
            analysis_id=started.analysis_id,
            actor_user_id=user.user_id,
            settings=cfg,
        )
        assert final is not None
        assert final.progress_percent == 100
        assert final.status in ("completed", "completed_with_warnings")
    finally:
        db.query(User).filter(User.email == email).delete()
        db.commit()
        db.close()
        engine.dispose()
