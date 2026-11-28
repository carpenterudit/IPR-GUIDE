"""Application configuration using Pydantic Settings v2."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


def _validate_postgres_url(value: str, field_name: str) -> str:
    """Ensure database URLs strictly use PostgreSQL (never SQLite)."""
    normalized = value.strip()
    lower = normalized.lower()
    if "sqlite" in lower:
        raise ValueError(f"{field_name} cannot use SQLite. PostgreSQL is required.")
    if not (
        lower.startswith("postgresql+psycopg://")
        or lower.startswith("postgresql://")
        or lower.startswith("postgres://")
    ):
        raise ValueError(
            f"{field_name} must be a PostgreSQL connection URL (e.g. postgresql+psycopg://...)."
        )
    if lower.startswith("postgres://"):
        normalized = "postgresql+psycopg://" + normalized[len("postgres://") :]
    elif lower.startswith("postgresql://"):
        normalized = "postgresql+psycopg://" + normalized[len("postgresql://") :]
    return normalized


class Settings(BaseSettings):
    """Validated runtime settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=(_BACKEND_ENV_FILE, ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        populate_by_name=True,
    )

    # Application metadata
    app_name: str = Field(default="IPR Guide", min_length=1)
    app_version: str = Field(default="0.1.0", min_length=1)
    app_env: Literal["development", "testing", "staging", "production"] = Field(
        default="development",
        validation_alias=AliasChoices("APP_ENV", "ENVIRONMENT"),
    )
    debug: bool = False
    api_v1_prefix: str = "/api/v1"

    # Security & CORS
    secret_key: str = Field(
        default="change-this-dev-secret-key-at-least-32-chars",
        min_length=16,
    )
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # JWT & Refresh Token Configuration
    jwt_algorithm: Literal["HS256"] = "HS256"
    access_token_expire_minutes: int = Field(default=15, ge=1, le=60)
    refresh_token_expire_days: int = Field(default=7, ge=1, le=90)
    refresh_cookie_name: str = Field(default="ipr_refresh_token", min_length=1)
    refresh_cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    refresh_cookie_secure: bool = False
    password_reset_expire_minutes: int = Field(default=15, ge=5, le=120)

    # PostgreSQL (Primary & ONLY database)
    database_url: str = Field(
        default="postgresql+psycopg://ipr_user:ipr_pass@127.0.0.1:5432/ipr_guide"
    )
    test_database_url: str | None = Field(default=None)
    db_pool_size: int = Field(default=5, ge=1, le=100)
    db_max_overflow: int = Field(default=10, ge=0, le=100)
    db_pool_timeout: int = Field(default=30, ge=1, le=300)
    db_pool_recycle: int = Field(default=1800, ge=60)

    # Redis & Sliding Window Rate Limiting
    redis_url: str = Field(default="redis://127.0.0.1:6379/0")
    rate_limit_backend: Literal["redis", "postgres"] = "redis"
    rate_limit_login_ip_max: int = Field(default=10, ge=1)
    rate_limit_login_ip_window_sec: int = Field(default=60, ge=1)
    rate_limit_login_acct_max: int = Field(default=5, ge=1)
    rate_limit_login_acct_window_sec: int = Field(default=300, ge=1)
    rate_limit_register_ip_max: int = Field(default=5, ge=1)
    rate_limit_register_ip_window_sec: int = Field(default=900, ge=1)
    rate_limit_reset_ip_max: int = Field(default=3, ge=1)
    rate_limit_reset_ip_window_sec: int = Field(default=900, ge=1)
    rate_limit_reset_acct_max: int = Field(default=3, ge=1)
    rate_limit_reset_acct_window_sec: int = Field(default=900, ge=1)
    rate_limit_refresh_ip_max: int = Field(default=30, ge=1)
    rate_limit_refresh_ip_window_sec: int = Field(default=60, ge=1)

    # AI / LLM Configuration (M4+)
    llm_provider: Literal["gemini", "mock"] = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = Field(default="gemini-2.5-flash", min_length=1)
    gemini_api_base_url: str = Field(
        default="https://generativelanguage.googleapis.com/v1beta", min_length=1
    )
    ai_timeout_seconds: float = Field(default=30.0, ge=2.0, le=120.0)
    ai_max_retries: int = Field(default=2, ge=0, le=5)
    ai_max_input_chars: int = Field(default=30000, ge=500, le=100000)
    ai_allow_fallback: bool = True

    # File Storage & Upload / Report Limits (M3 & M7)
    upload_dir: str = Field(default="./storage/uploads", min_length=1)
    report_dir: str = Field(default="./storage/reports", min_length=1)
    max_upload_mb: int = Field(default=10, ge=1, le=50)
    report_max_sources: int = Field(default=50, ge=1, le=200)

    # Prior Art Discovery & External Search Providers (M5)
    enable_openalex: bool = True
    enable_crossref: bool = True
    enable_arxiv: bool = True
    enable_demo_patent_corpus: bool = True
    enable_patentsview: bool = False
    patentsview_api_key: str = ""
    search_timeout_seconds: float = Field(default=12.0, ge=2.0, le=60.0)
    search_max_retries: int = Field(default=2, ge=0, le=4)
    search_max_results_per_provider: int = Field(default=8, ge=1, le=25)
    polite_email: str = Field(default="research@iprguide.local", min_length=3)

    # Semantic Similarity, Comparison & Gap Detection (M6)
    embedding_provider: Literal["none", "gemini", "local_hash"] = "none"
    gemini_embedding_model: str = Field(default="text-embedding-004", min_length=1)
    expected_embedding_dim: int | None = Field(default=None, ge=1, le=8192)
    enable_gemini_semantic_comparison: bool = False
    similarity_top_k_sources: int = Field(default=10, ge=1, le=25)
    similarity_tfidf_weight: float = Field(default=0.55, ge=0.0, le=1.0)
    similarity_embedding_weight: float = Field(default=0.45, ge=0.0, le=1.0)

    # Unified Async Analysis Pipeline (M9.1)
    pipeline_stale_timeout_seconds: int = Field(default=900, ge=10, le=86400)

    # SMTP Email Delivery for Password Reset (M10)
    frontend_base_url: str = Field(
        default="http://localhost:5173",
        min_length=1,
        validation_alias=AliasChoices("FRONTEND_BASE_URL", "FRONTEND_URL"),
    )
    smtp_enabled: bool = False
    smtp_host: str = ""
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_email: str = Field(default="no-reply@iprguide.local", min_length=3)
    smtp_from_name: str = Field(default="IPR Guide", min_length=1)
    smtp_use_tls: bool = True
    smtp_use_ssl: bool = False
    smtp_timeout_seconds: float = Field(default=10.0, ge=1.0, le=60.0)

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @field_validator("database_url")
    @classmethod
    def check_database_url(cls, value: str) -> str:
        return _validate_postgres_url(value, "DATABASE_URL")

    @field_validator("expected_embedding_dim", mode="before")
    @classmethod
    def check_expected_embedding_dim(cls, value: object) -> object:
        if value is None:
            return None
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("test_database_url")
    @classmethod
    def check_test_database_url(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return _validate_postgres_url(value, "TEST_DATABASE_URL")

    @field_validator("redis_url")
    @classmethod
    def check_redis_url(cls, value: str) -> str:
        cleaned = value.strip()
        lower = cleaned.lower()
        if not (lower.startswith("redis://") or lower.startswith("rediss://")):
            raise ValueError("REDIS_URL must start with redis:// or rediss://")
        return cleaned

    @model_validator(mode="after")
    def validate_production_secret(self) -> "Settings":
        if self.smtp_use_tls and self.smtp_use_ssl:
            raise ValueError("SMTP_USE_TLS and SMTP_USE_SSL cannot both be true.")
        if self.refresh_cookie_samesite == "none" and not self.refresh_cookie_secure:
            raise ValueError(
                "REFRESH_COOKIE_SECURE must be true when REFRESH_COOKIE_SAMESITE=none."
            )
        if self.app_env == "production":
            if "change-this" in self.secret_key.lower() or len(self.secret_key.strip()) < 32:
                raise ValueError(
                    "SECRET_KEY must be replaced with a random >= 32-char secret in production."
                )
            if self.debug:
                raise ValueError("DEBUG must be false when APP_ENV=production.")
        return self

    @property
    def cors_origins_list(self) -> list[str]:
        raw = self.cors_origins.strip()
        if not raw:
            return []
        if raw.startswith("["):
            parsed = json.loads(raw)
            return [
                str(item).strip().rstrip("/")
                for item in parsed
                if str(item).strip()
            ]
        return [item.strip().rstrip("/") for item in raw.split(",") if item.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
