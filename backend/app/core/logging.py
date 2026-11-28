"""Structured logging setup with automatic credential/secret redaction."""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from typing import Any

_SENSITIVE_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    # Mask user:password@ inside PostgreSQL or Redis URLs
    (re.compile(r"(://[^:\s/]+:)([^@\s]+)(@)"), r"\1***\3"),
    # Mask Bearer tokens
    (re.compile(r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE), r"\1***"),
    # Mask X-Api-Key headers/strings
    (
        re.compile(r"(X-Api-Key\s*[=:]\s*)([^\s,;'\"]+)", re.IGNORECASE),
        r"\1***",
    ),
    # Mask key=value secrets
    (
        re.compile(
            r"((?:password|passwd|new_password|current_password|password_hash|smtp_password|secret|secret_key|token|access_token|refresh_token|reset_token|ipr_refresh_token|api_key|gemini_api_key|patentsview_api_key|authorization)\s*[=:]\s*)([^\s,;'\"]+)",
            re.IGNORECASE,
        ),
        r"\1***",
    ),
    # Mask reset tokens embedded in query parameters (e.g. ?token=...)
    (
        re.compile(r"([?&]token=)([^\s&\"'<>]+)", re.IGNORECASE),
        r"\1***",
    ),
]

_PATH_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    # Windows drive paths (e.g. C:\Users\..., F:\Udit Minor 1\...)
    (re.compile(r"\b[A-Za-z]:\\(?:[^\r\n\"'<>|]+)"), "[PATH_REDACTED]"),
    # UNC network paths
    (re.compile(r"\\\\[^\s\"'<>|]+"), "[PATH_REDACTED]"),
    # Relative local storage paths
    (re.compile(r"\.?/(?:storage|uploads|reports)/(?:[^\s\"'<>|]+)"), "[PATH_REDACTED]"),
    # Common POSIX absolute filesystem prefixes (avoid touching /api/v1 routes)
    (
        re.compile(
            r"(?<![A-Za-z0-9:/])/(?:app|home|Users|var|tmp|opt|etc|srv|root|usr)/[^\s\"'<>|]*"
        ),
        "[PATH_REDACTED]",
    ),
]

_SENSITIVE_METADATA_KEYS = frozenset(
    {
        "password",
        "passwd",
        "new_password",
        "current_password",
        "password_hash",
        "smtp_password",
        "secret",
        "secret_key",
        "token",
        "access_token",
        "refresh_token",
        "reset_token",
        "token_hash",
        "api_key",
        "gemini_api_key",
        "patentsview_api_key",
        "authorization",
        "cookie",
        "set_cookie",
        "ipr_refresh_token",
        "file_path",
        "storage_path",
        "disk_path",
        "local_path",
        "traceback",
        "stack_trace",
    }
)


def redact_sensitive_text(text: str) -> str:
    """Scrub passwords, tokens, connection credentials, and local filesystem paths."""
    sanitized = text
    for pattern, replacement in _SENSITIVE_PATTERNS:
        sanitized = pattern.sub(replacement, sanitized)
    for pattern, replacement in _PATH_PATTERNS:
        sanitized = pattern.sub(replacement, sanitized)
    if "Traceback (most recent call last):" in sanitized:
        sanitized = sanitized.split("Traceback (most recent call last):")[0].strip()
        sanitized = (
            f"{sanitized} [STACK_TRACE_REDACTED]" if sanitized else "[STACK_TRACE_REDACTED]"
        )
    return sanitized


def sanitize_log_metadata(
    value: Any,
    *,
    _depth: int = 0,
) -> Any:
    """Recursively sanitize metadata payloads so secrets and local paths are never stored or returned."""
    if value is None:
        return None
    if _depth > 5:
        return "[TRUNCATED]"
    if isinstance(value, dict):
        sanitized: dict[str, Any] = {}
        for idx, (k, v) in enumerate(value.items()):
            if idx >= 40:
                sanitized["_truncated"] = True
                break
            key_str = str(k)[:80]
            if key_str.strip().lower() in _SENSITIVE_METADATA_KEYS:
                sanitized[key_str] = "[REDACTED]"
            else:
                sanitized[key_str] = sanitize_log_metadata(v, _depth=_depth + 1)
        return sanitized
    if isinstance(value, (list, tuple)):
        return [sanitize_log_metadata(item, _depth=_depth + 1) for item in list(value)[:40]]
    if isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, str):
        return redact_sensitive_text(value)[:500]
    return redact_sensitive_text(str(value))[:500]


class SecretRedactingFilter(logging.Filter):
    """Logging filter that ensures credentials are never emitted to logs."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_sensitive_text(record.msg)
        if record.args:
            if isinstance(record.args, dict):
                record.args = {
                    k: redact_sensitive_text(str(v)) if isinstance(v, str) else v
                    for k, v in record.args.items()
                }
            elif isinstance(record.args, tuple):
                record.args = tuple(
                    redact_sensitive_text(arg) if isinstance(arg, str) else arg
                    for arg in record.args
                )
        return True


class StructuredJsonFormatter(logging.Formatter):
    """Format log records as single-line JSON for reliable parsing."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": redact_sensitive_text(record.getMessage()),
        }
        if record.exc_info:
            payload["exception"] = redact_sensitive_text(
                self.formatException(record.exc_info)
            )
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(debug: bool = False) -> None:
    """Configure root and application loggers once on startup."""
    level = logging.DEBUG if debug else logging.INFO
    handler = logging.StreamHandler()
    handler.setFormatter(StructuredJsonFormatter())
    handler.addFilter(SecretRedactingFilter())

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.setLevel(level)
    root_logger.addHandler(handler)

    # Keep noisy third-party loggers tidy
    logging.getLogger("uvicorn.access").setLevel(logging.INFO)
    logging.getLogger("sqlalchemy.engine").setLevel(
        logging.INFO if debug else logging.WARNING
    )
