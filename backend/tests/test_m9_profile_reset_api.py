"""Targeted API & security tests for M9.3 Profile, Change Password, Forgot/Reset Password, and 429 Retry-After."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import hash_token
from app.main import app
from app.models.user import PasswordResetToken
from tests.test_auth_api import _InMemoryAuthSession
from tests.test_rate_limiter import _InMemoryRedisZSetClient


def test_m9_profile_retrieval_update_validation_and_unauthorized() -> None:
    db = _InMemoryAuthSession()

    def _override_db():
        with db.lock:
            yield db

    app.dependency_overrides[get_db] = _override_db
    try:
        with patch("app.api.v1.auth.rate_limiter.enforce", new=AsyncMock(return_value=[])):
            client = TestClient(app)

            # Unauthenticated -> 401
            assert client.get("/api/v1/users/me").status_code == 401
            assert client.patch("/api/v1/users/me", json={"name": "Nope"}).status_code == 401
            assert (
                client.post(
                    "/api/v1/users/me/change-password",
                    json={"current_password": "a", "new_password": "Password123"},
                ).status_code
                == 401
            )

            reg = client.post(
                "/api/v1/auth/register",
                json={
                    "name": "Profile User",
                    "email": "profile@example.com",
                    "password": "Password123",
                    "user_category": "student",
                    "organization": "MITS",
                },
            )
            assert reg.status_code == 201
            headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

            # Profile retrieval
            me = client.get("/api/v1/users/me", headers=headers)
            assert me.status_code == 200
            me_data = me.json()
            assert me_data["name"] == "Profile User"
            assert me_data["email"] == "profile@example.com"
            assert me_data["user_category"] == "student"
            assert me_data["organization"] == "MITS"
            assert "password_hash" not in me.text

            # Update validation failures -> 422
            assert (
                client.patch("/api/v1/users/me", headers=headers, json={"name": "A"}).status_code
                == 422
            )
            assert (
                client.patch(
                    "/api/v1/users/me",
                    headers=headers,
                    json={"user_category": "invalid_cat"},
                ).status_code
                == 422
            )

            # Valid update succeeds & preserves read-only email
            upd = client.patch(
                "/api/v1/users/me",
                headers=headers,
                json={
                    "name": "Updated Researcher",
                    "user_category": "researcher",
                    "organization": "IPR Lab",
                },
            )
            assert upd.status_code == 200
            assert upd.json()["name"] == "Updated Researcher"
            assert upd.json()["user_category"] == "researcher"
            assert upd.json()["organization"] == "IPR Lab"
            assert upd.json()["email"] == "profile@example.com"
    finally:
        app.dependency_overrides.clear()


def test_m9_change_password_policy_incorrect_current_and_session_revocation() -> None:
    db = _InMemoryAuthSession()

    def _override_db():
        with db.lock:
            yield db

    app.dependency_overrides[get_db] = _override_db
    try:
        with patch("app.api.v1.auth.rate_limiter.enforce", new=AsyncMock(return_value=[])):
            client = TestClient(app)
            reg = client.post(
                "/api/v1/auth/register",
                json={
                    "name": "Password Owner",
                    "email": "pw_owner@example.com",
                    "password": "Password123",
                },
            )
            assert reg.status_code == 201
            headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
            initial_cookie = reg.cookies.get("ipr_refresh_token")

            # Weak password policy failures -> 422
            for weak in ("short1", "NoDigitsHere", "12345678"):
                assert (
                    client.post(
                        "/api/v1/users/me/change-password",
                        headers=headers,
                        json={"current_password": "Password123", "new_password": weak},
                    ).status_code
                    == 422
                )

            # Wrong current password -> 401
            bad_cur = client.post(
                "/api/v1/users/me/change-password",
                headers=headers,
                json={"current_password": "WrongPassword1", "new_password": "NewPassword456"},
            )
            assert bad_cur.status_code == 401

            # Correct change password -> 200 and revokes active refresh session
            ok = client.post(
                "/api/v1/users/me/change-password",
                headers=headers,
                json={"current_password": "Password123", "new_password": "NewPassword456"},
            )
            assert ok.status_code == 200

            # Previous refresh cookie is now revoked
            post_rev = client.post(
                "/api/v1/auth/refresh", cookies={"ipr_refresh_token": initial_cookie}
            )
            assert post_rev.status_code == 401

            # Old password rejected, new password succeeds
            assert (
                client.post(
                    "/api/v1/auth/login",
                    json={"email": "pw_owner@example.com", "password": "Password123"},
                ).status_code
                == 401
            )
            assert (
                client.post(
                    "/api/v1/auth/login",
                    json={"email": "pw_owner@example.com", "password": "NewPassword456"},
                ).status_code
                == 200
            )
    finally:
        app.dependency_overrides.clear()


def test_m9_forgot_reset_tokens_single_use_expired_and_rate_limit_headers() -> None:
    db = _InMemoryAuthSession()

    def _override_db():
        with db.lock:
            yield db

    app.dependency_overrides[get_db] = _override_db
    fake_redis = _InMemoryRedisZSetClient()
    settings = get_settings()
    orig_reset_ip_max = settings.rate_limit_reset_ip_max
    orig_reset_acct_max = settings.rate_limit_reset_acct_max
    try:
        with patch("app.api.v1.auth.rate_limiter.enforce", new=AsyncMock(return_value=[])):
            client = TestClient(app)
            reg = client.post(
                "/api/v1/auth/register",
                json={
                    "name": "Recovery Tester",
                    "email": "recover@example.com",
                    "password": "Password123",
                },
            )
            assert reg.status_code == 201
            user = next(iter(db.users.values()))

            # Forgot password returns identical generic message without leaking tokens
            fp_known = client.post(
                "/api/v1/auth/forgot-password",
                json={"email": "recover@example.com"},
            )
            fp_unknown = client.post(
                "/api/v1/auth/forgot-password",
                json={"email": "nobody@example.com"},
            )
            assert fp_known.status_code == 200 and fp_unknown.status_code == 200
            assert fp_known.json()["message"] == fp_unknown.json()["message"]

            # Expired reset token rejected (400 INVALID_RESET_TOKEN)
            expired_raw = "expired-reset-token-minimum-len-24"
            db.reset_tokens[uuid.uuid4()] = PasswordResetToken(
                reset_id=uuid.uuid4(),
                user_id=user.user_id,
                token_hash=hash_token(expired_raw),
                expires_at=datetime.now(timezone.utc) - timedelta(minutes=2),
            )
            exp_res = client.post(
                "/api/v1/auth/reset-password",
                json={"token": expired_raw, "new_password": "FreshPassword789"},
            )
            assert exp_res.status_code == 400
            assert exp_res.json()["error"]["code"] == "INVALID_RESET_TOKEN"

            # Unknown invalid reset token rejected (400) & short token rejected (422)
            assert (
                client.post(
                    "/api/v1/auth/reset-password",
                    json={"token": "unknown-invalid-token-over-16-chars", "new_password": "FreshPassword789"},
                ).status_code
                == 400
            )
            assert (
                client.post(
                    "/api/v1/auth/reset-password",
                    json={"token": "short", "new_password": "FreshPassword789"},
                ).status_code
                == 422
            )

            # Valid single-use token succeeds once, then replay rejected (400)
            valid_raw = "valid-single-use-reset-token-over-24"
            db.reset_tokens[uuid.uuid4()] = PasswordResetToken(
                reset_id=uuid.uuid4(),
                user_id=user.user_id,
                token_hash=hash_token(valid_raw),
                expires_at=datetime.now(timezone.utc) + timedelta(minutes=15),
            )
            ok_reset = client.post(
                "/api/v1/auth/reset-password",
                json={"token": valid_raw, "new_password": "FreshPassword789"},
            )
            assert ok_reset.status_code == 200
            replay_reset = client.post(
                "/api/v1/auth/reset-password",
                json={"token": valid_raw, "new_password": "AnotherPassword999"},
            )
            assert replay_reset.status_code == 400

        # Real 429 + Retry-After header verification on forgot-password
        settings.rate_limit_reset_ip_max = 1
        settings.rate_limit_reset_acct_max = 1
        with patch("app.services.rate_limiter.redis_manager") as mock_mgr:
            mock_mgr.client = fake_redis
            rl_client = TestClient(app)
            first = rl_client.post(
                "/api/v1/auth/forgot-password",
                json={"email": "recover@example.com"},
            )
            assert first.status_code == 200
            second = rl_client.post(
                "/api/v1/auth/forgot-password",
                json={"email": "recover@example.com"},
            )
            assert second.status_code == 429
            assert int(second.headers["Retry-After"]) >= 1
            assert second.headers["X-RateLimit-Remaining"] == "0"
            assert second.json()["error"]["details"]["retry_after_seconds"] >= 1
    finally:
        settings.rate_limit_reset_ip_max = orig_reset_ip_max
        settings.rate_limit_reset_acct_max = orig_reset_acct_max
        app.dependency_overrides.clear()
