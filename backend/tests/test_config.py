"""Tests for Pydantic configuration validation and secret redaction."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.core.logging import redact_sensitive_text


def test_rejects_sqlite_database_url() -> None:
    with pytest.raises(ValidationError, match="SQLite"):
        Settings(database_url="sqlite:///./local.db")


def test_rejects_sqlite_test_database_url() -> None:
    with pytest.raises(ValidationError, match="SQLite"):
        Settings(test_database_url="sqlite+aiosqlite:///./test.db")


def test_normalizes_postgres_url_to_psycopg3() -> None:
    cfg = Settings(database_url="postgresql://user:pass@localhost:5432/ipr_guide")
    assert cfg.database_url.startswith("postgresql+psycopg://")


def test_rejects_invalid_redis_url() -> None:
    with pytest.raises(ValidationError, match="REDIS_URL"):
        Settings(redis_url="http://localhost:6379/0")


def test_cors_origins_comma_separated_and_json() -> None:
    cfg_csv = Settings(cors_origins="http://localhost:5173, http://127.0.0.1:5173")
    assert cfg_csv.cors_origins_list == [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    cfg_json = Settings(cors_origins='["http://localhost:5173"]')
    assert cfg_json.cors_origins_list == ["http://localhost:5173"]

    cfg_trailing = Settings(cors_origins="https://ipr-guide-web.onrender.com/")
    assert cfg_trailing.cors_origins_list == ["https://ipr-guide-web.onrender.com"]


def test_environment_and_frontend_url_aliases(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("FRONTEND_URL", "https://ipr-guide-web.onrender.com")
    cfg = Settings(
        _env_file=None,
        secret_key="x" * 40,
        debug=False,
    )
    assert cfg.app_env == "production"
    assert cfg.frontend_base_url == "https://ipr-guide-web.onrender.com"


def test_rejects_samesite_none_without_secure_cookie() -> None:
    with pytest.raises(ValidationError, match="REFRESH_COOKIE_SECURE"):
        Settings(
            _env_file=None,
            refresh_cookie_samesite="none",
            refresh_cookie_secure=False,
        )


def test_rejects_default_secret_in_production() -> None:
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        Settings(
            app_env="production",
            secret_key="change-this-dev-secret-key-at-least-32-chars",
        )


def test_redact_sensitive_text_masks_credentials() -> None:
    sample = (
        "Connecting to postgresql+psycopg://ipr_user:supersecret@127.0.0.1:5432/ipr_guide "
        "with Bearer eyJhbGciOiJIUzI1NiJ9.abc.def and gemini_api_key=AIzaSyTestKey123"
    )
    redacted = redact_sensitive_text(sample)
    assert "supersecret" not in redacted
    assert "eyJhbGciOiJIUzI1NiJ9" not in redacted
    assert "AIzaSyTestKey123" not in redacted
