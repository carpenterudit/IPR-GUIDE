"""API and service-layer unit tests for M2 Auth, Refresh Rotation, Reuse Detection, RBAC, and Rate Limiting."""

from __future__ import annotations

import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient

from app.api.deps import require_admin
from app.core.database import get_db
from app.core.security import create_access_token, hash_password, hash_token
from app.main import app
from app.models.system import SystemLog
from app.models.user import PasswordResetToken, RefreshToken, User


class _FakeExecuteResult:
    def __init__(self, scalar_value: Any = None) -> None:
        self._scalar = scalar_value

    def scalar_one_or_none(self) -> Any:
        return self._scalar

    def scalar_one(self) -> Any:
        return self._scalar


class _InMemoryAuthSession:
    """Thread-safe unit-test double simulating PostgreSQL row locking & updates (NOT SQLite)."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.users: dict[uuid.UUID, User] = {}
        self.refresh_tokens: dict[uuid.UUID, RefreshToken] = {}
        self.reset_tokens: dict[uuid.UUID, PasswordResetToken] = {}
        self.logs: list[SystemLog] = []
        self._pending: list[Any] = []

    def add(self, obj: Any) -> None:
        self._pending.append(obj)

    def flush(self) -> None:
        now = datetime.now(timezone.utc)
        for obj in list(self._pending):
            if isinstance(obj, User):
                if obj.user_id is None:
                    obj.user_id = uuid.uuid4()
                if obj.created_at is None:
                    obj.created_at = now
                if obj.updated_at is None:
                    obj.updated_at = now
                self.users[obj.user_id] = obj
            elif isinstance(obj, RefreshToken):
                if obj.token_id is None:
                    obj.token_id = uuid.uuid4()
                if obj.created_at is None:
                    obj.created_at = now
                self.refresh_tokens[obj.token_id] = obj
            elif isinstance(obj, PasswordResetToken):
                if obj.reset_id is None:
                    obj.reset_id = uuid.uuid4()
                if obj.created_at is None:
                    obj.created_at = now
                self.reset_tokens[obj.reset_id] = obj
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

    def execute(self, stmt: Any) -> _FakeExecuteResult:
        # Handle SQLAlchemy UPDATE statements used for family revocation
        if stmt.__class__.__name__ == "Update":
            table_name = stmt.table.name
            if table_name == "refresh_tokens":
                where_str = str(stmt.whereclause)
                params = stmt.compile().params
                now = params.get("revoked_at", datetime.now(timezone.utc))
                if "family_id" in where_str:
                    target_family = next(
                        v for k, v in params.items() if k.startswith("family_id")
                    )
                    for rt in self.refresh_tokens.values():
                        if rt.family_id == target_family and rt.revoked_at is None:
                            rt.revoked_at = now
                elif "user_id" in where_str:
                    target_user = next(
                        v for k, v in params.items() if k.startswith("user_id")
                    )
                    for rt in self.refresh_tokens.values():
                        if rt.user_id == target_user and rt.revoked_at is None:
                            rt.revoked_at = now
            return _FakeExecuteResult(None)

        # Handle SELECT statements
        compiled = stmt.compile()
        params = compiled.params
        sql_text = str(compiled)

        if "FROM users" in sql_text:
            for key, val in params.items():
                if key.startswith("email"):
                    found = next((u for u in self.users.values() if u.email == val), None)
                    return _FakeExecuteResult(found)
                if key.startswith("user_id"):
                    return _FakeExecuteResult(self.users.get(val))
        if "FROM refresh_tokens" in sql_text:
            for key, val in params.items():
                if key.startswith("token_hash"):
                    found = next(
                        (t for t in self.refresh_tokens.values() if t.token_hash == val),
                        None,
                    )
                    return _FakeExecuteResult(found)
        if "FROM password_reset_tokens" in sql_text:
            for key, val in params.items():
                if key.startswith("token_hash"):
                    found = next(
                        (t for t in self.reset_tokens.values() if t.token_hash == val),
                        None,
                    )
                    return _FakeExecuteResult(found)
        return _FakeExecuteResult(None)


@pytest.fixture()
def auth_client():
    fake_db = _InMemoryAuthSession()

    def _override_get_db():
        with fake_db.lock:
            yield fake_db

    app.dependency_overrides[get_db] = _override_get_db
    with (
        patch("app.api.v1.auth.rate_limiter.enforce", new=AsyncMock(return_value=[])),
        TestClient(app) as c,
    ):
        yield c, fake_db
    app.dependency_overrides.clear()


def test_register_login_me_profile_and_no_secret_leakage(auth_client) -> None:
    client, fake_db = auth_client

    reg = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Udit Carpenter",
            "email": "Udit@Example.EDU",
            "password": "Password123",
            "user_category": "student",
            "organization": "MITS",
        },
    )
    assert reg.status_code == 201
    reg_data = reg.json()
    assert reg_data["token_type"] == "bearer"
    assert reg_data["expires_in_seconds"] == 900
    assert reg_data["user"]["email"] == "udit@example.edu"
    assert "password_hash" not in reg_data["user"]
    assert "ipr_refresh_token" in reg.cookies

    # Duplicate email returns 409
    dup = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Duplicate",
            "email": "udit@example.edu",
            "password": "Password123",
        },
    )
    assert dup.status_code == 409

    # Stored password uses Argon2id and stored refresh token is SHA-256 hashed
    stored_user = next(iter(fake_db.users.values()))
    assert stored_user.password_hash.startswith("$argon2id$")
    raw_cookie = reg.cookies.get("ipr_refresh_token")
    stored_rt = next(iter(fake_db.refresh_tokens.values()))
    assert stored_rt.token_hash == hash_token(raw_cookie)
    assert stored_rt.token_hash != raw_cookie

    # /auth/me & /users/me succeed with Bearer token
    headers = {"Authorization": f"Bearer {reg_data['access_token']}"}
    me_res = client.get("/api/v1/auth/me", headers=headers)
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "udit@example.edu"

    # Unauthenticated /auth/me returns 401
    unauth = client.get("/api/v1/auth/me")
    assert unauth.status_code == 401
    assert unauth.headers.get("WWW-Authenticate") == "Bearer"

    # Invalid login returns safe 401
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "udit@example.edu", "password": "WrongPassword1"},
    )
    assert bad_login.status_code == 401
    assert bad_login.json()["error"]["message"] == "Invalid email or password."

    # Audit logs never contain raw passwords or tokens
    for entry in fake_db.logs:
        assert "Password123" not in entry.message
        assert raw_cookie not in entry.message


def test_refresh_rotation_reuse_detection_and_logout(auth_client) -> None:
    client, fake_db = auth_client

    reg = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Token Tester",
            "email": "tokens@example.com",
            "password": "Password123",
        },
    )
    assert reg.status_code == 201
    old_refresh = reg.cookies.get("ipr_refresh_token")
    assert old_refresh is not None

    # Rotate refresh token
    ref1 = client.post("/api/v1/auth/refresh", cookies={"ipr_refresh_token": old_refresh})
    assert ref1.status_code == 200
    new_refresh = ref1.cookies.get("ipr_refresh_token")
    assert new_refresh is not None and new_refresh != old_refresh

    # Replay old_refresh -> reuse detected! Entire family must be revoked (401)
    replay = client.post("/api/v1/auth/refresh", cookies={"ipr_refresh_token": old_refresh})
    assert replay.status_code == 401
    assert replay.json()["error"]["code"] == "AUTH_REFRESH_REUSE_DETECTED"

    # Now even new_refresh (same family) is rejected because the family was revoked
    after_compromise = client.post(
        "/api/v1/auth/refresh", cookies={"ipr_refresh_token": new_refresh}
    )
    assert after_compromise.status_code == 401

    # Login again and test logout revocation
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "tokens@example.com", "password": "Password123"},
    )
    assert login_res.status_code == 200
    active_refresh = login_res.cookies.get("ipr_refresh_token")

    logout_res = client.post(
        "/api/v1/auth/logout", cookies={"ipr_refresh_token": active_refresh}
    )
    assert logout_res.status_code == 200

    post_logout = client.post(
        "/api/v1/auth/refresh", cookies={"ipr_refresh_token": active_refresh}
    )
    assert post_logout.status_code == 401


def test_concurrent_refresh_requests_only_one_succeeds(auth_client) -> None:
    client, _ = auth_client
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Concurrent User",
            "email": "race@example.com",
            "password": "Password123",
        },
    )
    cookie_val = reg.cookies.get("ipr_refresh_token")

    def _call_refresh() -> int:
        res = client.post("/api/v1/auth/refresh", cookies={"ipr_refresh_token": cookie_val})
        return res.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = list(pool.map(lambda _: _call_refresh(), range(2)))

    assert sorted(statuses) == [200, 401]


def test_rbac_user_vs_admin_and_inactive_user_403(auth_client) -> None:
    client, fake_db = auth_client

    # Add temporary test route guarded by require_admin to test RBAC dependency directly
    @app.get("/api/v1/_test/admin-only")
    def _admin_probe(_admin: User = Depends(require_admin)) -> dict[str, str]:
        return {"ok": "admin"}

    try:
        regular = User(
            user_id=uuid.uuid4(),
            name="Regular",
            email="regular@example.com",
            password_hash=hash_password("Password123"),
            role="user",
            user_category="inventor",
            is_active=True,
        )
        admin = User(
            user_id=uuid.uuid4(),
            name="Admin",
            email="admin@example.com",
            password_hash=hash_password("Password123"),
            role="admin",
            user_category="researcher",
            is_active=True,
        )
        inactive = User(
            user_id=uuid.uuid4(),
            name="Inactive",
            email="inactive@example.com",
            password_hash=hash_password("Password123"),
            role="user",
            user_category="inventor",
            is_active=False,
        )
        for u in (regular, admin, inactive):
            fake_db.users[u.user_id] = u

        user_jwt, _ = create_access_token(regular.user_id, "user")
        admin_jwt, _ = create_access_token(admin.user_id, "admin")
        inactive_jwt, _ = create_access_token(inactive.user_id, "user")

        assert (
            client.get(
                "/api/v1/_test/admin-only",
                headers={"Authorization": f"Bearer {user_jwt}"},
            ).status_code
            == 403
        )
        assert (
            client.get(
                "/api/v1/_test/admin-only",
                headers={"Authorization": f"Bearer {admin_jwt}"},
            ).status_code
            == 200
        )
        assert (
            client.get(
                "/api/v1/auth/me",
                headers={"Authorization": f"Bearer {inactive_jwt}"},
            ).status_code
            == 403
        )
    finally:
        app.routes[:] = [r for r in app.routes if getattr(r, "path", None) != "/api/v1/_test/admin-only"]


def test_expired_refresh_token_and_password_reset_flow(auth_client) -> None:
    client, fake_db = auth_client
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Reset Tester",
            "email": "reset@example.com",
            "password": "Password123",
        },
    )
    assert reg.status_code == 201
    user = next(iter(fake_db.users.values()))

    # Force refresh token expiration
    for rt in fake_db.refresh_tokens.values():
        rt.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)

    expired_res = client.post(
        "/api/v1/auth/refresh",
        cookies={"ipr_refresh_token": reg.cookies.get("ipr_refresh_token")},
    )
    assert expired_res.status_code == 401
    assert expired_res.json()["error"]["code"] == "AUTH_REFRESH_EXPIRED"

    # Create reset token directly and consume via /auth/reset-password
    raw_reset = "unit-test-reset-token-at-least-24-chars"
    fake_db.reset_tokens[uuid.uuid4()] = PasswordResetToken(
        reset_id=uuid.uuid4(),
        user_id=user.user_id,
        token_hash=hash_token(raw_reset),
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=15),
    )

    reset_ok = client.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_reset, "new_password": "NewPassword456"},
    )
    assert reset_ok.status_code == 200

    # Reusing reset token fails
    reset_reuse = client.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_reset, "new_password": "AnotherPassword789"},
    )
    assert reset_reuse.status_code == 400

    # Login succeeds with new password
    login_new = client.post(
        "/api/v1/auth/login",
        json={"email": "reset@example.com", "password": "NewPassword456"},
    )
    assert login_new.status_code == 200


def test_http_429_rate_limit_headers_on_auth_endpoints() -> None:
    from app.core.config import get_settings
    from tests.test_rate_limiter import _InMemoryRedisZSetClient

    fake_db = _InMemoryAuthSession()

    def _override_get_db():
        with fake_db.lock:
            yield fake_db

    app.dependency_overrides[get_db] = _override_get_db
    fake_redis = _InMemoryRedisZSetClient()
    settings = get_settings()
    original_acct_max = settings.rate_limit_login_acct_max
    settings.rate_limit_login_acct_max = 2
    try:
        with (
            patch("app.services.rate_limiter.redis_manager") as mock_mgr,
            TestClient(app) as c,
        ):
            mock_mgr.client = fake_redis
            for _ in range(2):
                res = c.post(
                    "/api/v1/auth/login",
                    json={"email": "limit@example.com", "password": "BadPassword1"},
                )
                assert res.status_code == 401
                assert "X-RateLimit-Limit" in res.headers
                assert "X-RateLimit-Remaining" in res.headers

            blocked = c.post(
                "/api/v1/auth/login",
                json={"email": "limit@example.com", "password": "BadPassword1"},
            )
            assert blocked.status_code == 429
            assert int(blocked.headers["Retry-After"]) >= 1
            assert blocked.headers["X-RateLimit-Remaining"] == "0"
            assert blocked.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
    finally:
        settings.rate_limit_login_acct_max = original_acct_max
        app.dependency_overrides.clear()
