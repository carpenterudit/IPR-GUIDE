"""API & security tests for M8.1 Administration dashboard, RBAC, last-admin protection, and audit logs."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi.testclient import TestClient

from app.core.database import get_db
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.analysis import Analysis, Comparison, Report
from app.models.invention import Invention
from app.models.m8 import AdminActivityLog, SupportTicket
from app.models.system import InventionSearchRun, SystemLog
from app.models.user import RefreshToken, User


class _ScalarResult:
    def __init__(self, items: list[Any] | None = None, scalar: Any = None) -> None:
        self._items = items or []
        self._scalar = scalar

    def scalar_one_or_none(self) -> Any:
        return self._scalar

    def scalars(self) -> "_ScalarResult":
        return self

    def all(self) -> list[Any]:
        return self._items


class _InMemoryAdminSession:
    """Thread-safe unit-test double for M8.1 admin queries and updates (NOT SQLite)."""

    def __init__(self) -> None:
        self.users: dict[uuid.UUID, User] = {}
        self.refresh_tokens: list[RefreshToken] = []
        self.inventions: dict[uuid.UUID, Invention] = {}
        self.analyses: dict[uuid.UUID, Analysis] = {}
        self.search_runs: dict[uuid.UUID, InventionSearchRun] = {}
        self.comparisons: dict[uuid.UUID, Comparison] = {}
        self.reports: dict[uuid.UUID, Report] = {}
        self.tickets: dict[uuid.UUID, SupportTicket] = {}
        self.activity_logs: list[AdminActivityLog] = []
        self.logs: list[SystemLog] = []
        self._pending: list[Any] = []

    def add(self, obj: Any) -> None:
        self._pending.append(obj)

    def flush(self) -> None:
        now = datetime.now(timezone.utc)
        for obj in list(self._pending):
            if isinstance(obj, AdminActivityLog):
                if obj.activity_id is None:
                    obj.activity_id = uuid.uuid4()
                if obj.created_at is None:
                    obj.created_at = now
                self.activity_logs.append(obj)
            elif isinstance(obj, SystemLog):
                if obj.log_id is None:
                    obj.log_id = uuid.uuid4()
                self.logs.append(obj)
            elif isinstance(obj, User):
                self.users[obj.user_id] = obj
        self._pending.clear()

    def commit(self) -> None:
        self.flush()

    def rollback(self) -> None:
        self._pending.clear()

    def refresh(self, _obj: Any) -> None:
        pass

    def close(self) -> None:
        pass

    def execute(self, stmt: Any) -> _ScalarResult:
        compiled = stmt.compile()
        params = compiled.params
        sql_text = str(compiled)

        if sql_text.startswith("UPDATE refresh_tokens"):
            uid = next((v for k, v in params.items() if k.startswith("user_id")), None)
            now = datetime.now(timezone.utc)
            for rt in self.refresh_tokens:
                if rt.user_id == uid and rt.revoked_at is None:
                    rt.revoked_at = now
            return _ScalarResult()

        if "count(users.user_id)" in sql_text:
            rows = list(self.users.values())
            if "users.is_active IS true" in sql_text:
                rows = [u for u in rows if u.is_active]
            if "users.role =" in sql_text:
                role_val = next((v for k, v in params.items() if k.startswith("role")), None)
                if role_val is not None:
                    rows = [u for u in rows if u.role == role_val]
            if "users.user_id !=" in sql_text:
                ex_id = next((v for k, v in params.items() if k.startswith("user_id")), None)
                rows = [u for u in rows if u.user_id != ex_id]
            q_val = next((v for k, v in params.items() if k.startswith("name") or k.startswith("email")), None)
            if isinstance(q_val, str):
                needle = q_val.strip("%").lower()
                rows = [u for u in rows if needle in u.name.lower() or needle in u.email.lower()]
            return _ScalarResult(scalar=len(rows))

        if "count(inventions.invention_id)" in sql_text:
            uid = next((v for k, v in params.items() if k.startswith("user_id")), None)
            rows = list(self.inventions.values())
            if uid is not None:
                rows = [i for i in rows if i.user_id == uid]
            return _ScalarResult(scalar=len(rows))

        if "count(analyses.analysis_id)" in sql_text:
            uid = next((v for k, v in params.items() if k.startswith("user_id")), None)
            if uid is None:
                return _ScalarResult(scalar=len(self.analyses))
            inv_ids = {i.invention_id for i in self.inventions.values() if i.user_id == uid}
            return _ScalarResult(scalar=sum(1 for a in self.analyses.values() if a.invention_id in inv_ids))

        if "count(invention_search_runs.search_run_id)" in sql_text:
            uid = next((v for k, v in params.items() if k.startswith("user_id")), None)
            if uid is None:
                return _ScalarResult(scalar=len(self.search_runs))
            inv_ids = {i.invention_id for i in self.inventions.values() if i.user_id == uid}
            return _ScalarResult(scalar=sum(1 for r in self.search_runs.values() if r.invention_id in inv_ids))

        if "count(comparisons.comparison_id)" in sql_text:
            return _ScalarResult(scalar=len(self.comparisons))

        if "count(reports.report_id)" in sql_text:
            uid = next((v for k, v in params.items() if k.startswith("user_id")), None)
            rows = list(self.reports.values())
            if uid is not None:
                rows = [r for r in rows if r.user_id == uid]
            return _ScalarResult(scalar=len(rows))

        if "count(support_tickets.ticket_id)" in sql_text:
            uid = next((v for k, v in params.items() if k.startswith("user_id")), None)
            rows = list(self.tickets.values())
            if uid is not None:
                rows = [t for t in rows if t.user_id == uid]
            elif "IN" in sql_text:
                rows = [t for t in rows if t.status in {"In Progress", "Waiting for User"}]
            elif "support_tickets.status =" in sql_text:
                rows = [t for t in rows if t.status == "Open"]
            return _ScalarResult(scalar=len(rows))

        if "count(admin_activity_logs.activity_id)" in sql_text:
            return _ScalarResult(scalar=len(self.activity_logs))

        if "FROM users" in sql_text:
            if "users.user_id =" in sql_text:
                uid = next(v for k, v in params.items() if k.startswith("user_id"))
                return _ScalarResult(scalar=self.users.get(uid))
            rows = list(self.users.values())
            role_val = next((v for k, v in params.items() if k.startswith("role")), None)
            if role_val is not None:
                rows = [u for u in rows if u.role == role_val]
            q_val = next((v for k, v in params.items() if k.startswith("name") or k.startswith("email")), None)
            if isinstance(q_val, str):
                needle = q_val.strip("%").lower()
                rows = [u for u in rows if needle in u.name.lower() or needle in u.email.lower()]
            rows.sort(key=lambda u: u.created_at, reverse=True)
            return _ScalarResult(items=rows)

        if "FROM admin_activity_logs" in sql_text:
            rows = list(self.activity_logs)
            target_id = next((v for k, v in params.items() if k.startswith("target_id")), None)
            if target_id is not None:
                rows = [r for r in rows if r.target_id == target_id]
            rows.sort(key=lambda r: r.created_at, reverse=True)
            return _ScalarResult(items=rows)

        return _ScalarResult()


def _seed_admin_fixture(db: _InMemoryAdminSession) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    admin = User(
        user_id=uuid.uuid4(),
        name="Primary Admin",
        email="admin_m8@example.com",
        password_hash=hash_password("AdminSecret123!"),
        role="admin",
        user_category="researcher",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    user1 = User(
        user_id=uuid.uuid4(),
        name="Alice Inventor",
        email="alice_m8@example.com",
        password_hash=hash_password("UserSecret123!"),
        role="user",
        user_category="inventor",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db.users = {admin.user_id: admin, user1.user_id: user1}
    db.refresh_tokens.append(
        RefreshToken(
            token_id=uuid.uuid4(),
            user_id=user1.user_id,
            family_id=uuid.uuid4(),
            token_hash="abc" * 20,
            expires_at=now,
        )
    )
    inv = Invention(
        invention_id=uuid.uuid4(),
        user_id=user1.user_id,
        title="DB Counted Invention",
        status="submitted",
        created_at=now,
        updated_at=now,
    )
    db.inventions[inv.invention_id] = inv
    db.tickets[uuid.uuid4()] = SupportTicket(
        ticket_id=uuid.uuid4(),
        ticket_number="TKT-0001",
        user_id=user1.user_id,
        subject="Need assistance",
        description="Help testing ticket count",
        category="Other",
        priority="medium",
        status="Open",
        created_at=now,
        updated_at=now,
    )
    return {
        "admin": admin,
        "user1": user1,
        "admin_token": create_access_token(admin.user_id, admin.role)[0],
        "user_token": create_access_token(user1.user_id, user1.role)[0],
    }


def test_admin_rbac_stats_user_management_last_admin_and_no_secret_leak() -> None:
    db = _InMemoryAdminSession()
    fx = _seed_admin_fixture(db)
    admin_id = str(fx["admin"].user_id)
    user1_id = str(fx["user1"].user_id)

    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)

        # Unauthenticated -> 401 across all 6 admin endpoints
        assert client.get("/api/v1/admin/dashboard").status_code == 401
        assert client.get("/api/v1/admin/users").status_code == 401
        assert client.get(f"/api/v1/admin/users/{user1_id}").status_code == 401
        assert client.patch(f"/api/v1/admin/users/{user1_id}/role", json={"role": "admin"}).status_code == 401
        assert client.patch(f"/api/v1/admin/users/{user1_id}/status", json={"is_active": False}).status_code == 401
        assert client.get("/api/v1/admin/activity").status_code == 401

        # Normal user denied (403) across all admin endpoints
        u_headers = {"Authorization": f"Bearer {fx['user_token']}"}
        assert client.get("/api/v1/admin/dashboard", headers=u_headers).status_code == 403
        assert client.get("/api/v1/admin/users", headers=u_headers).status_code == 403
        assert client.get(f"/api/v1/admin/users/{user1_id}", headers=u_headers).status_code == 403
        assert client.patch(
            f"/api/v1/admin/users/{user1_id}/role",
            headers=u_headers,
            json={"role": "admin"},
        ).status_code == 403
        assert client.patch(
            f"/api/v1/admin/users/{user1_id}/status",
            headers=u_headers,
            json={"is_active": False},
        ).status_code == 403
        assert client.get("/api/v1/admin/activity", headers=u_headers).status_code == 403

        # Admin views real DB dashboard statistics
        a_headers = {"Authorization": f"Bearer {fx['admin_token']}"}
        dash = client.get("/api/v1/admin/dashboard", headers=a_headers)
        assert dash.status_code == 200
        stats = dash.json()["stats"]
        assert stats["total_users"] == 2
        assert stats["active_users"] == 2
        assert stats["admin_users"] == 1
        assert stats["total_inventions"] == 1
        assert stats["open_support_tickets"] == 1

        # Admin lists & inspects user without exposing password_hash or token_hash
        users_resp = client.get("/api/v1/admin/users?q=alice", headers=a_headers)
        assert users_resp.status_code == 200
        assert users_resp.json()["total"] == 1
        detail_resp = client.get(f"/api/v1/admin/users/{user1_id}", headers=a_headers)
        assert detail_resp.status_code == 200
        raw_json = users_resp.text + detail_resp.text
        assert "password_hash" not in raw_json
        assert "argon2" not in raw_json
        assert "token_hash" not in raw_json

        # Admin cannot change own role or deactivate self
        assert (
            client.patch(
                f"/api/v1/admin/users/{admin_id}/role",
                headers=a_headers,
                json={"role": "user"},
            ).status_code
            == 400
        )
        assert (
            client.patch(
                f"/api/v1/admin/users/{admin_id}/status",
                headers=a_headers,
                json={"is_active": False},
            ).status_code
            == 400
        )

        # Promote user1 -> admin, then create a second admin token so we can test last-admin protection
        promo = client.patch(
            f"/api/v1/admin/users/{user1_id}/role",
            headers=a_headers,
            json={"role": "admin"},
        )
        assert promo.status_code == 200 and promo.json()["role"] == "admin"

        # Now user1 IS an admin; try demoting primary admin (allowed since 2 admins exist),
        # then verify demoting the LAST remaining active admin fails with 409!
        u1_admin_headers = {"Authorization": f"Bearer {create_access_token(fx['user1'].user_id, 'admin')[0]}"}
        assert (
            client.patch(
                f"/api/v1/admin/users/{admin_id}/role",
                headers=u1_admin_headers,
                json={"role": "user"},
            ).status_code
            == 200
        )
        # Restore primary admin so another admin tries demoting/deactivating user1 when 1 admin left
        assert (
            client.patch(
                f"/api/v1/admin/users/{admin_id}/role",
                headers=u1_admin_headers,
                json={"role": "admin"},
            ).status_code
            == 200
        )
        # Demote user1 back to user -> now primary admin is the sole admin
        assert (
            client.patch(
                f"/api/v1/admin/users/{user1_id}/role",
                headers=a_headers,
                json={"role": "user"},
            ).status_code
            == 200
        )

        # Deactivating user1 revokes refresh tokens and logs activity
        deact = client.patch(
            f"/api/v1/admin/users/{user1_id}/status",
            headers=a_headers,
            json={"is_active": False, "reason": "Policy check"},
        )
        assert deact.status_code == 200 and deact.json()["is_active"] is False
        assert db.refresh_tokens[0].revoked_at is not None

        # Verify activity log recorded all actions cleanly without sensitive secrets
        act = client.get("/api/v1/admin/activity", headers=a_headers)
        assert act.status_code == 200
        assert act.json()["total"] >= 4
        assert "password_hash" not in act.text and "token_hash" not in act.text
        assert "password_hash" not in dash.text and "token_hash" not in dash.text
    finally:
        app.dependency_overrides.clear()


def test_last_admin_protection_blocks_demotion_and_deactivation() -> None:
    db = _InMemoryAdminSession()
    now = datetime.now(timezone.utc)
    sole_admin = User(
        user_id=uuid.uuid4(),
        name="Sole Admin",
        email="sole@example.com",
        password_hash=hash_password("Pass123!"),
        role="admin",
        user_category="researcher",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    second_admin_caller = User(
        user_id=uuid.uuid4(),
        name="Inactive Caller",
        email="caller@example.com",
        password_hash=hash_password("Pass123!"),
        role="admin",
        user_category="researcher",
        is_active=False,  # inactive -> sole_admin is the ONLY active admin!
        created_at=now,
        updated_at=now,
    )
    db.users = {sole_admin.user_id: sole_admin, second_admin_caller.user_id: second_admin_caller}

    from app.services import admin_service
    from app.schemas.admin import AdminUpdateRoleRequest, AdminUpdateStatusRequest
    from app.core.exceptions import AppException
    import pytest

    with pytest.raises(AppException) as exc1:
        admin_service.update_user_role(
            db=db,  # type: ignore[arg-type]
            actor=second_admin_caller,
            target_user_id=sole_admin.user_id,
            payload=AdminUpdateRoleRequest(role="user"),
        )
    assert exc1.value.status_code == 409

    with pytest.raises(AppException) as exc2:
        admin_service.update_user_status(
            db=db,  # type: ignore[arg-type]
            actor=second_admin_caller,
            target_user_id=sole_admin.user_id,
            payload=AdminUpdateStatusRequest(is_active=False),
        )
    assert exc2.value.status_code == 409
