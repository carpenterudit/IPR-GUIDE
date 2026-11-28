"""API & security tests for M8.3 Support Center tickets, replies, ownership, attachments, and admin triage."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.database import get_db
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.m8 import AdminActivityLog, SupportTicket, SupportTicketMessage
from app.models.system import SystemLog
from app.models.user import User
from app.services import support_service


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


class _InMemorySupportSession:
    """Thread-safe unit-test double for M8.3 support ticket models (NOT SQLite)."""

    def __init__(self) -> None:
        self.users: dict[uuid.UUID, User] = {}
        self.tickets: dict[uuid.UUID, SupportTicket] = {}
        self.messages: dict[uuid.UUID, SupportTicketMessage] = {}
        self.activity_logs: list[AdminActivityLog] = []
        self.logs: list[SystemLog] = []
        self._pending: list[Any] = []

    def add(self, obj: Any) -> None:
        self._pending.append(obj)

    def flush(self) -> None:
        now = datetime.now(timezone.utc)
        for obj in list(self._pending):
            if isinstance(obj, SupportTicket):
                if obj.ticket_id is None:
                    obj.ticket_id = uuid.uuid4()
                if obj.created_at is None:
                    obj.created_at = now
                if obj.updated_at is None:
                    obj.updated_at = now
                if obj.messages is None:
                    obj.messages = []
                self.tickets[obj.ticket_id] = obj
            elif isinstance(obj, SupportTicketMessage):
                if obj.message_id is None:
                    obj.message_id = uuid.uuid4()
                if obj.created_at is None:
                    obj.created_at = now
                self.messages[obj.message_id] = obj
                t = self.tickets.get(obj.ticket_id)
                if t is not None and obj not in t.messages:
                    t.messages.append(obj)
            elif isinstance(obj, AdminActivityLog):
                if obj.activity_id is None:
                    obj.activity_id = uuid.uuid4()
                if obj.created_at is None:
                    obj.created_at = now
                self.activity_logs.append(obj)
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

    def execute(self, stmt: Any) -> _ScalarResult:
        compiled = stmt.compile()
        params = compiled.params
        sql_text = str(compiled)

        if "FROM users" in sql_text:
            uid = next(v for k, v in params.items() if k.startswith("user_id"))
            return _ScalarResult(scalar=self.users.get(uid))

        if "count(support_tickets.ticket_id)" in sql_text:
            rows = list(self.tickets.values())
            uid = next((v for k, v in params.items() if k.startswith("user_id")), None)
            if uid is not None:
                rows = [t for t in rows if t.user_id == uid]
            st = next((v for k, v in params.items() if k.startswith("status")), None)
            if st is not None:
                rows = [t for t in rows if t.status == st]
            return _ScalarResult(scalar=len(rows))

        if "FROM support_tickets" in sql_text:
            if "support_tickets.ticket_id =" in sql_text:
                tid = next(v for k, v in params.items() if k.startswith("ticket_id"))
                return _ScalarResult(scalar=self.tickets.get(tid))
            rows = list(self.tickets.values())
            uid = next((v for k, v in params.items() if k.startswith("user_id")), None)
            if uid is not None:
                rows = [t for t in rows if t.user_id == uid]
            st = next((v for k, v in params.items() if k.startswith("status")), None)
            if st is not None:
                rows = [t for t in rows if t.status == st]
            rows.sort(key=lambda r: r.created_at, reverse=True)
            return _ScalarResult(items=rows)

        return _ScalarResult()


def test_support_ticket_lifecycle_ownership_attachments_and_admin_triage(tmp_path: Path) -> None:
    db = _InMemorySupportSession()
    now = datetime.now(timezone.utc)
    user_a = User(
        user_id=uuid.uuid4(),
        name="Ticket Owner",
        email="tkt_a@example.com",
        password_hash=hash_password("Pass123!"),
        role="user",
        user_category="inventor",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    user_b = User(
        user_id=uuid.uuid4(),
        name="Other User",
        email="tkt_b@example.com",
        password_hash=hash_password("Pass123!"),
        role="user",
        user_category="student",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    admin = User(
        user_id=uuid.uuid4(),
        name="Support Admin",
        email="tkt_admin@example.com",
        password_hash=hash_password("AdminPass123!"),
        role="admin",
        user_category="researcher",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db.users = {user_a.user_id: user_a, user_b.user_id: user_b, admin.user_id: admin}

    h_a = {"Authorization": f"Bearer {create_access_token(user_a.user_id, 'user')[0]}"}
    h_b = {"Authorization": f"Bearer {create_access_token(user_b.user_id, 'user')[0]}"}
    h_adm = {"Authorization": f"Bearer {create_access_token(admin.user_id, 'admin')[0]}"}

    cfg = Settings(
        database_url="postgresql+psycopg://u:p@127.0.0.1:5432/db",
        upload_dir=str(tmp_path / "support_uploads"),
    )

    app.dependency_overrides[get_db] = lambda: db
    try:
        with patch.object(support_service, "get_settings", return_value=cfg):
            client = TestClient(app)

            # Unauthenticated -> 401
            assert client.get("/api/v1/support/tickets").status_code == 401

            # Create ticket as User A
            created = client.post(
                "/api/v1/support/tickets",
                headers=h_a,
                json={
                    "subject": "PDF Report timeout question",
                    "description": "My technical PDF report generation showed an unexpected warning.",
                    "category": "PDF Reports",
                    "priority": "high",
                },
            )
            assert created.status_code == 201
            tkt = created.json()
            tid = tkt["ticket_id"]
            assert tkt["status"] == "Open"
            assert tkt["ticket_number"].startswith("TKT-")
            assert len(tkt["messages"]) == 1

            # User A sees it; User B sees 0 tickets and gets 403 on User A's ticket
            assert client.get("/api/v1/support/tickets", headers=h_a).json()["total"] == 1
            assert client.get("/api/v1/support/tickets", headers=h_b).json()["total"] == 0
            assert client.get(f"/api/v1/support/tickets/{tid}", headers=h_b).status_code == 403
            assert (
                client.post(
                    f"/api/v1/support/tickets/{tid}/messages",
                    headers=h_b,
                    json={"body": "Unauthorized snooping reply"},
                ).status_code
                == 403
            )

            # Normal user cannot call any admin support endpoint -> 403
            assert client.get("/api/v1/admin/support/tickets", headers=h_a).status_code == 403
            assert (
                client.patch(
                    f"/api/v1/admin/support/tickets/{tid}",
                    headers=h_a,
                    json={"status": "Closed"},
                ).status_code
                == 403
            )
            assert (
                client.post(
                    f"/api/v1/admin/support/tickets/{tid}/messages",
                    headers=h_a,
                    json={"body": "Escalation spoof"},
                ).status_code
                == 403
            )

            # Cross-user private attachment upload rejected (403)
            assert (
                client.post(
                    f"/api/v1/support/tickets/{tid}/attachments",
                    headers=h_b,
                    files={"file": ("snoop.txt", b"Attempted cross-user attachment", "text/plain")},
                ).status_code
                == 403
            )

            # Owner replies & uploads valid .txt attachment safely
            reply = client.post(
                f"/api/v1/support/tickets/{tid}/messages",
                headers=h_a,
                json={"body": "Here is additional context from my run."},
            )
            assert reply.status_code == 201

            good_att = client.post(
                f"/api/v1/support/tickets/{tid}/attachments",
                headers=h_a,
                files={"file": ("../../log.txt", b"Sample harmless text log", "text/plain")},
                data={"body": "Attached error snippet"},
            )
            assert good_att.status_code == 201
            assert ".." not in good_att.json()["attachment_file_name"]
            assert "support_uploads" not in good_att.text
            saved_msg = db.messages[uuid.UUID(good_att.json()["message_id"])]
            assert (
                tmp_path / "support_uploads" / str(user_a.user_id) / str(saved_msg.attachment_storage_key)
            ).is_file()

            # Spoofed PE binary disguised as .txt rejected (400)
            bad_att = client.post(
                f"/api/v1/support/tickets/{tid}/attachments",
                headers=h_a,
                files={"file": ("payload.txt", b"MZ\x90\x00binary", "text/plain")},
            )
            assert bad_att.status_code == 400

            # Admin views all tickets, assigns & updates status, replies, and logs AdminActivityLog
            adm_list = client.get("/api/v1/admin/support/tickets?status=Open", headers=h_adm)
            assert adm_list.status_code == 200 and adm_list.json()["total"] == 1

            adm_upd = client.patch(
                f"/api/v1/admin/support/tickets/{tid}",
                headers=h_adm,
                json={"status": "In Progress", "assigned_admin_id": str(admin.user_id)},
            )
            assert adm_upd.status_code == 200
            assert adm_upd.json()["status"] == "In Progress"
            assert adm_upd.json()["assigned_admin_id"] == str(admin.user_id)

            adm_rep = client.post(
                f"/api/v1/admin/support/tickets/{tid}/messages",
                headers=h_adm,
                json={"body": "Investigated and resolved your warning.", "status": "Resolved"},
            )
            assert adm_rep.status_code == 201
            assert adm_rep.json()["sender_role"] == "admin"
            assert db.tickets[uuid.UUID(tid)].status == "Resolved"
            assert len(db.activity_logs) == 2
    finally:
        app.dependency_overrides.clear()
