"""Unit tests for Argon2id password hashing, JWT access tokens, and opaque token hashing."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.core.config import Settings
from app.core.exceptions import AppException
from app.core.security import (
    create_access_token,
    decode_access_token,
    generate_opaque_token,
    hash_password,
    hash_rate_limit_account,
    hash_token,
    verify_password,
)


def test_argon2id_password_hashing_and_verification() -> None:
    raw = "StrongPass123"
    hashed = hash_password(raw)
    assert hashed.startswith("$argon2id$")
    assert raw not in hashed

    valid, needs_rehash = verify_password(raw, hashed)
    assert valid is True
    assert needs_rehash is False

    bad_valid, _ = verify_password("WrongPass123", hashed)
    assert bad_valid is False


def test_jwt_access_token_15_min_expiry_and_claims() -> None:
    cfg = Settings(secret_key="test-secret-key-at-least-32-chars-long")
    user_id = uuid.uuid4()
    token, expires_in = create_access_token(user_id=user_id, role="user", settings=cfg)

    assert expires_in == 900  # 15 minutes
    decoded = decode_access_token(token, settings=cfg)
    assert decoded["sub"] == str(user_id)
    assert decoded["role"] == "user"
    assert decoded["type"] == "access"
    assert decoded["exp"] - decoded["iat"] == 900


def test_jwt_rejects_expired_tampered_and_wrong_type_tokens() -> None:
    cfg = Settings(secret_key="test-secret-key-at-least-32-chars-long")
    now = datetime.now(timezone.utc)

    expired_token = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "role": "user",
            "type": "access",
            "iat": int((now - timedelta(minutes=20)).timestamp()),
            "exp": int((now - timedelta(minutes=5)).timestamp()),
        },
        cfg.secret_key,
        algorithm=cfg.jwt_algorithm,
    )
    with pytest.raises(AppException) as exc_expired:
        decode_access_token(expired_token, settings=cfg)
    assert exc_expired.value.status_code == 401
    assert exc_expired.value.code == "AUTH_TOKEN_EXPIRED"

    wrong_type_token = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "role": "user",
            "type": "refresh",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=10)).timestamp()),
        },
        cfg.secret_key,
        algorithm=cfg.jwt_algorithm,
    )
    with pytest.raises(AppException) as exc_type:
        decode_access_token(wrong_type_token, settings=cfg)
    assert exc_type.value.status_code == 401

    with pytest.raises(AppException) as exc_bad:
        decode_access_token("not.a.valid.jwt", settings=cfg)
    assert exc_bad.value.status_code == 401


def test_opaque_token_and_sha256_hashing() -> None:
    t1 = generate_opaque_token()
    t2 = generate_opaque_token()
    assert t1 != t2
    assert len(t1) >= 40
    assert len(hash_token(t1)) == 64
    assert hash_token(t1) != t1
    assert hash_rate_limit_account("  User@Example.EDU ") == hash_rate_limit_account(
        "user@example.edu"
    )
