"""API tests for M8.2 Learn IPR topics, search, categories, progress, and user-isolated bookmarks."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi.testclient import TestClient

from app.core.database import get_db
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.m8 import LearningBookmark, LearningProgress, LearningTopic
from app.models.user import User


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


class _InMemoryLearningSession:
    """Thread-safe unit-test double for M8.2 learning models (NOT SQLite)."""

    def __init__(self) -> None:
        self.users: dict[uuid.UUID, User] = {}
        self.topics: dict[uuid.UUID, LearningTopic] = {}
        self.progress: dict[tuple[uuid.UUID, uuid.UUID], LearningProgress] = {}
        self.bookmarks: dict[tuple[uuid.UUID, uuid.UUID], LearningBookmark] = {}
        self._pending: list[Any] = []
        self._deletes: list[Any] = []

    def add(self, obj: Any) -> None:
        self._pending.append(obj)

    def delete(self, obj: Any) -> None:
        self._deletes.append(obj)

    def flush(self) -> None:
        now = datetime.now(timezone.utc)
        for obj in list(self._pending):
            if isinstance(obj, LearningTopic):
                if obj.topic_id is None:
                    obj.topic_id = uuid.uuid4()
                self.topics[obj.topic_id] = obj
            elif isinstance(obj, LearningProgress):
                if obj.progress_id is None:
                    obj.progress_id = uuid.uuid4()
                if obj.last_viewed_at is None:
                    obj.last_viewed_at = now
                self.progress[(obj.user_id, obj.topic_id)] = obj
            elif isinstance(obj, LearningBookmark):
                if obj.bookmark_id is None:
                    obj.bookmark_id = uuid.uuid4()
                if obj.created_at is None:
                    obj.created_at = now
                self.bookmarks[(obj.user_id, obj.topic_id)] = obj
        self._pending.clear()

        for obj in list(self._deletes):
            if isinstance(obj, LearningBookmark):
                self.bookmarks.pop((obj.user_id, obj.topic_id), None)
        self._deletes.clear()

    def commit(self) -> None:
        self.flush()

    def rollback(self) -> None:
        self._pending.clear()
        self._deletes.clear()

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

        if "FROM learning_topics" in sql_text:
            rows = sorted(self.topics.values(), key=lambda t: t.sort_order)
            return _ScalarResult(items=rows)

        if "FROM learning_progress" in sql_text:
            uid = next(v for k, v in params.items() if k.startswith("user_id"))
            tid = next((v for k, v in params.items() if k.startswith("topic_id")), None)
            if tid is not None:
                return _ScalarResult(scalar=self.progress.get((uid, tid)))
            rows = [p for (u, _), p in self.progress.items() if u == uid]
            rows.sort(key=lambda r: r.last_viewed_at, reverse=True)
            return _ScalarResult(items=rows)

        if "FROM learning_bookmarks" in sql_text:
            uid = next(v for k, v in params.items() if k.startswith("user_id"))
            tid = next((v for k, v in params.items() if k.startswith("topic_id")), None)
            if tid is not None:
                return _ScalarResult(scalar=self.bookmarks.get((uid, tid)))
            rows = [b for (u, _), b in self.bookmarks.items() if u == uid]
            rows.sort(key=lambda r: r.created_at, reverse=True)
            return _ScalarResult(items=rows)

        return _ScalarResult()


def test_learn_ipr_topics_search_progress_and_bookmark_isolation() -> None:
    db = _InMemoryLearningSession()
    now = datetime.now(timezone.utc)
    user_a = User(
        user_id=uuid.uuid4(),
        name="Learner A",
        email="learner_a@example.com",
        password_hash=hash_password("Pass123!"),
        role="user",
        user_category="student",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    user_b = User(
        user_id=uuid.uuid4(),
        name="Learner B",
        email="learner_b@example.com",
        password_hash=hash_password("Pass123!"),
        role="user",
        user_category="inventor",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db.users = {user_a.user_id: user_a, user_b.user_id: user_b}
    token_a = create_access_token(user_a.user_id, user_a.role)[0]
    token_b = create_access_token(user_b.user_id, user_b.role)[0]

    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        # Unauthenticated -> 401
        assert client.get("/api/v1/learning/topics").status_code == 401

        h_a = {"Authorization": f"Bearer {token_a}"}
        h_b = {"Authorization": f"Bearer {token_b}"}

        # 12 curated topics returned
        topics_resp = client.get("/api/v1/learning/topics", headers=h_a)
        assert topics_resp.status_code == 200
        topics_data = topics_resp.json()
        assert topics_data["total"] == 12
        assert "not constitute legal advice" in topics_data["educational_disclaimer"].lower()

        # Search + level filter
        filtered = client.get("/api/v1/learning/topics?q=prior-art&level=advanced", headers=h_a)
        assert filtered.status_code == 200
        assert filtered.json()["total"] == 1
        assert filtered.json()["items"][0]["slug"] == "prior-art-research"

        # Categories
        cats = client.get("/api/v1/learning/categories", headers=h_a)
        assert cats.status_code == 200 and cats.json()["total"] >= 4

        # Topic detail + authoritative official citations + related topics + invalid slug 404
        detail = client.get("/api/v1/learning/topics/patents", headers=h_a)
        assert detail.status_code == 200
        detail_json = detail.json()
        assert any("ipindia.gov.in" in s["url"] for s in detail_json["authoritative_sources"])
        assert len(detail_json["related_topics"]) >= 2
        assert client.get("/api/v1/learning/topics/non-existent-slug", headers=h_a).status_code == 404

        patents_id = detail_json["topic_id"]

        # Progress scoped per user
        prog = client.post(
            "/api/v1/learning/progress",
            headers=h_a,
            json={"topic_id": patents_id, "status": "completed", "progress_percent": 100},
        )
        assert prog.status_code == 200 and prog.json()["status"] == "completed"
        assert client.get("/api/v1/learning/progress", headers=h_a).json()["total"] == 1
        assert client.get("/api/v1/learning/progress", headers=h_b).json()["total"] == 0

        # Bookmark created by User A cannot be read or deleted by User B
        bm = client.post("/api/v1/learning/bookmarks", headers=h_a, json={"topic_id": patents_id})
        assert bm.status_code == 201
        assert client.get("/api/v1/learning/bookmarks", headers=h_a).json()["total"] == 1
        assert client.get("/api/v1/learning/bookmarks", headers=h_b).json()["total"] == 0
        assert client.delete(f"/api/v1/learning/bookmarks/{patents_id}", headers=h_b).status_code == 404
        # User A's bookmark still exists, and User A can delete it cleanly
        assert client.get("/api/v1/learning/bookmarks", headers=h_a).json()["total"] == 1
        assert client.delete(f"/api/v1/learning/bookmarks/{patents_id}", headers=h_a).status_code == 200
        assert client.get("/api/v1/learning/bookmarks", headers=h_a).json()["total"] == 0
    finally:
        app.dependency_overrides.clear()
