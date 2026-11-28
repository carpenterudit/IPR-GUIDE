"""M10 security contract, RBAC matrix, PostgreSQL-only policy, and legal disclaimer audit tests."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.api.deps import get_current_user
from app.core.database import engine, get_db
from app.data.learn_ipr_topics import CURATED_LEARNING_TOPICS, LEARN_IPR_DISCLAIMER
from app.main import app
from app.models.user import User
from app.schemas.comparison import GAP_LEGAL_DISCLAIMER, SIMILARITY_SCORE_DISCLAIMER
from app.services.analysis_service import PRELIMINARY_RESEARCH_DISCLAIMER


class _NoQuerySession:
    """Dummy DB dependency ensuring auth/RBAC checks reject before touching SQL."""

    def close(self) -> None:
        pass


_PUBLIC_ENDPOINTS: set[tuple[str, str]] = {
    ("GET", "/"),
    ("GET", "/health"),
    ("GET", "/api/v1/health"),
    ("POST", "/api/v1/auth/register"),
    ("POST", "/api/v1/auth/login"),
    ("POST", "/api/v1/auth/refresh"),
    ("POST", "/api/v1/auth/logout"),
    ("POST", "/api/v1/auth/forgot-password"),
    ("POST", "/api/v1/auth/reset-password"),
}


def test_m10_postgresql_only_driver_enforced() -> None:
    assert engine.dialect.name == "postgresql"
    assert "sqlite" not in str(engine.url).lower()


def test_m10_every_protected_api_route_requires_authentication() -> None:
    app.dependency_overrides[get_db] = lambda: _NoQuerySession()
    spec = app.openapi()
    sample_uuid = str(uuid.uuid4())

    checked = 0
    try:
        with TestClient(app) as client:
            for path, methods in spec["paths"].items():
                for method in methods:
                    upper = method.upper()
                    if upper not in {"GET", "POST", "PUT", "PATCH", "DELETE"}:
                        continue
                    if (upper, path) in _PUBLIC_ENDPOINTS:
                        continue

                    concrete_path = (
                        path.replace("{invention_id}", sample_uuid)
                        .replace("{document_id}", sample_uuid)
                        .replace("{analysis_id}", sample_uuid)
                        .replace("{source_id}", sample_uuid)
                        .replace("{run_id}", sample_uuid)
                        .replace("{comparison_id}", sample_uuid)
                        .replace("{report_id}", sample_uuid)
                        .replace("{user_id}", sample_uuid)
                        .replace("{topic_id}", sample_uuid)
                        .replace("{ticket_id}", sample_uuid)
                        .replace("{log_id}", sample_uuid)
                        .replace("{slug}", "patentability-basics")
                    )
                    res = client.request(upper, concrete_path)
                    assert res.status_code == 401, f"{upper} {path} returned {res.status_code}"
                    checked += 1
    finally:
        app.dependency_overrides.clear()

    assert checked >= 60


def test_m10_every_admin_route_rejects_ordinary_user_with_403() -> None:
    regular_user = User(
        user_id=uuid.uuid4(),
        name="Ordinary User",
        email="ordinary@example.edu",
        password_hash="hashed",
        role="user",
        user_category="inventor",
        is_active=True,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    app.dependency_overrides[get_db] = lambda: _NoQuerySession()
    app.dependency_overrides[get_current_user] = lambda: regular_user

    spec = app.openapi()
    sample_uuid = str(uuid.uuid4())
    admin_ops = 0

    try:
        with TestClient(app) as client:
            for path, methods in spec["paths"].items():
                if not path.startswith("/api/v1/admin/"):
                    continue
                for method in methods:
                    upper = method.upper()
                    if upper not in {"GET", "POST", "PUT", "PATCH", "DELETE"}:
                        continue
                    concrete_path = (
                        path.replace("{user_id}", sample_uuid)
                        .replace("{source_id}", sample_uuid)
                        .replace("{log_id}", sample_uuid)
                        .replace("{ticket_id}", sample_uuid)
                    )
                    res = client.request(upper, concrete_path)
                    assert res.status_code == 403, f"{upper} {path} returned {res.status_code}"
                    admin_ops += 1
    finally:
        app.dependency_overrides.clear()

    assert admin_ops == 15


def test_m10_legal_and_model_estimate_disclaimers_preserved() -> None:
    lower_prelim = PRELIMINARY_RESEARCH_DISCLAIMER.lower()
    assert "preliminary" in lower_prelim and "research" in lower_prelim
    assert "not legal advice" in lower_prelim or "not constitute legal advice" in lower_prelim

    lower_score = SIMILARITY_SCORE_DISCLAIMER.lower()
    assert "estimate" in lower_score
    assert "not" in lower_score and "legal" in lower_score
    assert "not" in GAP_LEGAL_DISCLAIMER.lower() and "novel" in GAP_LEGAL_DISCLAIMER.lower()

    assert "not legal advice" in LEARN_IPR_DISCLAIMER.lower() or "not constitute legal advice" in LEARN_IPR_DISCLAIMER.lower()
    assert len(CURATED_LEARNING_TOPICS) >= 12
