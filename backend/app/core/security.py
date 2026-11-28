"""Security utilities: Argon2id password hashing, JWT access tokens, and SHA-256 token hashing."""

from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import status
from jwt import ExpiredSignatureError, InvalidTokenError

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException

# OWASP-aligned Argon2id defaults
_password_hasher = PasswordHasher(
    time_cost=2,
    memory_cost=65536,
    parallelism=2,
)


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> tuple[bool, bool]:
    """Verify a plaintext password against an Argon2id hash.

    Returns (is_valid, needs_rehash).
    """
    try:
        valid = _password_hasher.verify(password_hash, plain_password)
        if not valid:
            return False, False
        return True, _password_hasher.check_needs_rehash(password_hash)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False, False


def create_access_token(
    user_id: uuid.UUID,
    role: str,
    settings: Settings | None = None,
) -> tuple[str, int]:
    """Create a short-lived signed JWT access token (default 15 minutes)."""
    cfg = settings or get_settings()
    now = datetime.now(timezone.utc)
    expires_delta = timedelta(minutes=cfg.access_token_expire_minutes)
    exp = now + expires_delta

    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role,
        "type": "access",
        "jti": str(uuid.uuid4()),
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(payload, cfg.secret_key, algorithm=cfg.jwt_algorithm)
    return token, int(expires_delta.total_seconds())


def decode_access_token(
    token: str,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Decode and validate a JWT access token; raises 401 AppException on any failure."""
    cfg = settings or get_settings()
    auth_headers = {"WWW-Authenticate": "Bearer"}
    try:
        payload = jwt.decode(
            token,
            cfg.secret_key,
            algorithms=[cfg.jwt_algorithm],
            options={"require": ["sub", "role", "exp", "iat", "type"]},
        )
    except ExpiredSignatureError as exc:
        raise AppException(
            code="AUTH_TOKEN_EXPIRED",
            message="Access token has expired.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            headers=auth_headers,
        ) from exc
    except InvalidTokenError as exc:
        raise AppException(
            code="AUTH_INVALID_TOKEN",
            message="Invalid authentication token.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            headers=auth_headers,
        ) from exc

    if payload.get("type") != "access":
        raise AppException(
            code="AUTH_INVALID_TOKEN",
            message="Invalid authentication token type.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            headers=auth_headers,
        )
    return payload


def generate_opaque_token() -> str:
    """Generate a cryptographically random URL-safe opaque token."""
    return secrets.token_urlsafe(48)


def hash_token(raw_token: str) -> str:
    """Compute a 64-char SHA-256 hex digest for storing tokens safely in PostgreSQL."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def hash_rate_limit_account(email: str) -> str:
    """Normalize and hash an account identifier for rate-limit keys."""
    normalized = email.strip().lower()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()
