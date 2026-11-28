"""M10 tests for SMTP password-reset delivery, secret redaction, and production config hardening."""

from __future__ import annotations

import logging
import smtplib
import uuid
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.core.database import get_db
from app.core.logging import redact_sensitive_text, sanitize_log_metadata
from app.core.security import hash_password
from app.main import app
from app.models.system import SystemLog
from app.models.user import PasswordResetToken, User
from app.services import email_service


class _FakeScalarResult:
    def __init__(self, scalar: object = None) -> None:
        self._scalar = scalar

    def scalar_one_or_none(self) -> object:
        return self._scalar


class _ForgotPasswordFakeSession:
    def __init__(self, user: User) -> None:
        self.user = user
        self.reset_tokens: list[PasswordResetToken] = []
        self.logs: list[SystemLog] = []
        self._pending: list[object] = []

    def execute(self, stmt):  # type: ignore[no-untyped-def]
        text_sql = str(stmt)
        if "FROM users" in text_sql:
            params = stmt.compile().params
            email_arg = next(iter(params.values()), None)
            if email_arg == self.user.email:
                return _FakeScalarResult(self.user)
        return _FakeScalarResult(None)

    def add(self, obj: object) -> None:
        self._pending.append(obj)

    def commit(self) -> None:
        for obj in self._pending:
            if isinstance(obj, PasswordResetToken):
                self.reset_tokens.append(obj)
            elif isinstance(obj, SystemLog):
                self.logs.append(obj)
        self._pending.clear()


def test_m10_production_config_and_smtp_tls_ssl_validation() -> None:
    with pytest.raises(ValidationError, match="SMTP_USE_TLS and SMTP_USE_SSL"):
        Settings(smtp_use_tls=True, smtp_use_ssl=True)

    with pytest.raises(ValidationError, match="DEBUG must be false"):
        Settings(
            app_env="production",
            debug=True,
            secret_key="a" * 32,
        )

    with pytest.raises(ValidationError, match="SECRET_KEY"):
        Settings(
            app_env="production",
            debug=False,
            secret_key="too-short-secret",
        )

    valid_prod = Settings(
        app_env="production",
        debug=False,
        secret_key="x" * 40,
        smtp_enabled=True,
        smtp_host="smtp.example.edu",
        smtp_port=587,
        smtp_use_tls=True,
        smtp_use_ssl=False,
    )
    assert valid_prod.app_env == "production"


def test_m10_logging_masks_smtp_password_and_reset_url_tokens() -> None:
    raw = (
        "smtp_password=TopSecretSmtp99! "
        "reset_link=https://app.example.edu/reset-password?token=SecretOpaqueResetToken12345"
    )
    scrubbed = redact_sensitive_text(raw)
    assert "TopSecretSmtp99" not in scrubbed
    assert "SecretOpaqueResetToken12345" not in scrubbed
    assert "?token=***" in scrubbed

    meta = sanitize_log_metadata({"smtp_password": "secret", "nested": "?token=abc123"})
    assert meta["smtp_password"] == "[REDACTED]"
    assert "abc123" not in meta["nested"]


def test_m10_email_service_disabled_tls_dispatch_and_failure_isolation() -> None:
    disabled_cfg = Settings(smtp_enabled=False)
    res_disabled = email_service.send_password_reset_email(
        recipient_email="user@example.edu",
        raw_token="raw-token-value-123456",
        settings=disabled_cfg,
    )
    assert res_disabled.sent is False
    assert res_disabled.mode == "disabled"

    misconfigured_cfg = Settings(smtp_enabled=True, smtp_host="   ")
    res_misconf = email_service.send_password_reset_email(
        recipient_email="user@example.edu",
        raw_token="raw-token-value-123456",
        settings=misconfigured_cfg,
    )
    assert res_misconf.sent is False
    assert res_misconf.mode == "misconfigured"

    enabled_cfg = Settings(
        smtp_enabled=True,
        smtp_host="smtp.example.edu",
        smtp_port=587,
        smtp_username="mailer",
        smtp_password="smtp-secret-value",
        smtp_from_email="no-reply@example.edu",
        smtp_use_tls=True,
        smtp_use_ssl=False,
        frontend_base_url="https://ipr.example.edu",
    )

    smtp_instance = MagicMock()
    smtp_cm = MagicMock()
    smtp_cm.__enter__.return_value = smtp_instance
    smtp_cm.__exit__.return_value = False

    with patch("app.services.email_service.smtplib.SMTP", return_value=smtp_cm) as smtp_cls:
        res_ok = email_service.send_password_reset_email(
            recipient_email="inventor@example.edu",
            raw_token="OpaqueResetTok+123",
            settings=enabled_cfg,
        )

    assert res_ok.sent is True
    assert res_ok.mode == "smtp"
    smtp_cls.assert_called_once_with(host="smtp.example.edu", port=587, timeout=10.0)
    smtp_instance.starttls.assert_called_once()
    smtp_instance.login.assert_called_once_with("mailer", "smtp-secret-value")
    smtp_instance.send_message.assert_called_once()
    sent_msg = smtp_instance.send_message.call_args[0][0]
    assert sent_msg["To"] == "inventor@example.edu"
    body_text = sent_msg.get_body(preferencelist=("plain",)).get_content()
    assert "https://ipr.example.edu/reset-password?token=OpaqueResetTok%2B123" in body_text

    # SMTP failure must be handled safely without raising
    with patch(
        "app.services.email_service.smtplib.SMTP",
        side_effect=smtplib.SMTPConnectError(421, b"Service unavailable"),
    ):
        res_err = email_service.send_password_reset_email(
            recipient_email="inventor@example.edu",
            raw_token="OpaqueResetTok123",
            settings=enabled_cfg,
        )
    assert res_err.sent is False
    assert res_err.mode == "failed"


def test_m10_forgot_password_endpoint_smtp_integration_and_no_secret_leak(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)
    user = User(
        user_id=uuid.uuid4(),
        name="Reset Test",
        email="reset.m10@example.edu",
        password_hash=hash_password("InitialPass1"),
        role="user",
        user_category="inventor",
        is_active=True,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    fake_db = _ForgotPasswordFakeSession(user=user)
    app.dependency_overrides[get_db] = lambda: fake_db

    cfg = Settings(
        smtp_enabled=True,
        smtp_host="smtp.example.edu",
        smtp_port=587,
        smtp_username="mailer",
        smtp_password="SuperSmtpPassword999",
        smtp_use_tls=True,
        smtp_use_ssl=False,
        rate_limit_backend="postgres",
    )

    try:
        with (
            patch("app.api.v1.auth.get_settings", return_value=cfg),
            patch("app.api.v1.auth.rate_limiter.enforce", return_value=None),
            patch(
                "app.services.email_service.smtplib.SMTP",
                side_effect=smtplib.SMTPException("Auth rejected with secret"),
            ),
            TestClient(app) as client,
        ):
            # Known user with failing SMTP -> still generic 200 OK + redacted SystemLog warning
            res_known = client.post(
                "/api/v1/auth/forgot-password",
                json={"email": "reset.m10@example.edu"},
            )
            # Unknown user -> identical generic 200 OK (non-enumerating)
            res_unknown = client.post(
                "/api/v1/auth/forgot-password",
                json={"email": "missing.user@example.edu"},
            )
    finally:
        app.dependency_overrides.clear()

    assert res_known.status_code == 200
    assert res_unknown.status_code == 200
    assert res_known.json() == res_unknown.json()
    assert len(fake_db.reset_tokens) == 1
    assert any(log.level == "WARNING" and log.module == "auth" for log in fake_db.logs)
    combined_logs = " ".join(log.message for log in fake_db.logs) + " " + caplog.text
    assert "SuperSmtpPassword999" not in combined_logs
