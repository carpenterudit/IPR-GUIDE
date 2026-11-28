"""Authentication, rotating refresh token, password reset, and user profile service."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.core.security import (
    create_access_token,
    generate_opaque_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.models.system import SystemLog
from app.models.user import PasswordResetToken, RefreshToken, User
from app.schemas.auth import (
    AuthTokenResponse,
    ChangePasswordRequest,
    LoginRequest,
    RegisterRequest,
    UpdateProfileRequest,
    UserPublicResponse,
)

logger = logging.getLogger(__name__)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _write_audit_log(
    db: Session,
    level: str,
    message: str,
    user_id: uuid.UUID | None = None,
    metadata: dict[str, str] | None = None,
) -> None:
    """Persist redacted operational security audit events."""
    db.add(
        SystemLog(
            user_id=user_id,
            level=level,
            module="auth",
            message=message,
            metadata_json=metadata,
        )
    )


def _issue_session_tokens(
    db: Session,
    user: User,
    ip_address: str | None,
    user_agent: str | None,
    settings: Settings,
    family_id: uuid.UUID | None = None,
) -> tuple[AuthTokenResponse, str, RefreshToken]:
    """Create JWT access token and persist a hashed opaque refresh token."""
    access_token, expires_in_seconds = create_access_token(
        user_id=user.user_id,
        role=user.role,
        settings=settings,
    )
    raw_refresh = generate_opaque_token()
    now = _utcnow()
    refresh_row = RefreshToken(
        user_id=user.user_id,
        family_id=family_id or uuid.uuid4(),
        token_hash=hash_token(raw_refresh),
        ip_address=ip_address[:45] if ip_address else None,
        user_agent=user_agent[:300] if user_agent else None,
        expires_at=now + timedelta(days=settings.refresh_token_expire_days),
    )
    db.add(refresh_row)
    db.flush()

    response = AuthTokenResponse(
        access_token=access_token,
        expires_in_seconds=expires_in_seconds,
        user=UserPublicResponse.model_validate(user),
    )
    return response, raw_refresh, refresh_row


def register_user(
    db: Session,
    payload: RegisterRequest,
    ip_address: str | None,
    user_agent: str | None,
    settings: Settings | None = None,
) -> tuple[AuthTokenResponse, str]:
    """Register a new user with Argon2id password hash and issue initial session."""
    cfg = settings or get_settings()
    normalized_email = str(payload.email).strip().lower()

    existing = db.execute(
        select(User).where(User.email == normalized_email)
    ).scalar_one_or_none()
    if existing is not None:
        raise AppException(
            code="EMAIL_ALREADY_REGISTERED",
            message="An account with this email already exists.",
            status_code=status.HTTP_409_CONFLICT,
        )

    user = User(
        name=payload.name,
        email=normalized_email,
        password_hash=hash_password(payload.password),
        role="user",
        user_category=payload.user_category,
        organization=payload.organization.strip() if payload.organization else None,
        is_active=True,
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise AppException(
            code="EMAIL_ALREADY_REGISTERED",
            message="An account with this email already exists.",
            status_code=status.HTTP_409_CONFLICT,
        ) from exc

    auth_response, raw_refresh, _ = _issue_session_tokens(
        db=db,
        user=user,
        ip_address=ip_address,
        user_agent=user_agent,
        settings=cfg,
    )
    _write_audit_log(
        db=db,
        level="INFO",
        message="User registered successfully.",
        user_id=user.user_id,
    )
    db.commit()
    return auth_response, raw_refresh


def authenticate_user(
    db: Session,
    payload: LoginRequest,
    ip_address: str | None,
    user_agent: str | None,
    settings: Settings | None = None,
) -> tuple[AuthTokenResponse, str]:
    """Verify credentials with Argon2id and issue JWT + rotating refresh token."""
    cfg = settings or get_settings()
    normalized_email = str(payload.email).strip().lower()
    auth_headers = {"WWW-Authenticate": "Bearer"}

    user = db.execute(
        select(User).where(User.email == normalized_email)
    ).scalar_one_or_none()
    if user is None:
        _write_audit_log(
            db=db,
            level="WARNING",
            message="Failed login attempt for unknown account.",
        )
        db.commit()
        raise AppException(
            code="AUTH_INVALID_CREDENTIALS",
            message="Invalid email or password.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            headers=auth_headers,
        )

    is_valid, needs_rehash = verify_password(payload.password, user.password_hash)
    if not is_valid:
        _write_audit_log(
            db=db,
            level="WARNING",
            message="Failed login attempt due to invalid credentials.",
            user_id=user.user_id,
        )
        db.commit()
        raise AppException(
            code="AUTH_INVALID_CREDENTIALS",
            message="Invalid email or password.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            headers=auth_headers,
        )

    if not user.is_active:
        _write_audit_log(
            db=db,
            level="WARNING",
            message="Login blocked for deactivated account.",
            user_id=user.user_id,
        )
        db.commit()
        raise AppException(
            code="AUTH_INACTIVE_ACCOUNT",
            message="User account is deactivated.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    if needs_rehash:
        user.password_hash = hash_password(payload.password)

    auth_response, raw_refresh, _ = _issue_session_tokens(
        db=db,
        user=user,
        ip_address=ip_address,
        user_agent=user_agent,
        settings=cfg,
    )
    _write_audit_log(
        db=db,
        level="INFO",
        message="User logged in successfully.",
        user_id=user.user_id,
    )
    db.commit()
    return auth_response, raw_refresh


def refresh_session(
    db: Session,
    raw_refresh_token: str | None,
    ip_address: str | None,
    user_agent: str | None,
    settings: Settings | None = None,
) -> tuple[AuthTokenResponse, str]:
    """Validate and rotate a refresh token; revoke entire family on token reuse."""
    cfg = settings or get_settings()
    auth_headers = {"WWW-Authenticate": "Bearer"}
    if not raw_refresh_token:
        raise AppException(
            code="AUTH_REFRESH_MISSING",
            message="Refresh token is missing.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            headers=auth_headers,
        )

    token_digest = hash_token(raw_refresh_token)
    token_row = db.execute(
        select(RefreshToken)
        .where(RefreshToken.token_hash == token_digest)
        .with_for_update()
    ).scalar_one_or_none()

    if token_row is None:
        raise AppException(
            code="AUTH_REFRESH_INVALID",
            message="Invalid refresh token.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            headers=auth_headers,
        )

    now = _utcnow()

    # Reuse detection: an already-revoked token was presented again
    if token_row.revoked_at is not None:
        db.execute(
            update(RefreshToken)
            .where(
                RefreshToken.family_id == token_row.family_id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        _write_audit_log(
            db=db,
            level="WARNING",
            message="Refresh token reuse detected; revoked entire token family.",
            user_id=token_row.user_id,
            metadata={"family_id": str(token_row.family_id)},
        )
        db.commit()
        raise AppException(
            code="AUTH_REFRESH_REUSE_DETECTED",
            message="Session invalidated due to refresh token reuse. Please log in again.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            headers=auth_headers,
        )

    if _as_utc(token_row.expires_at) <= now:
        token_row.revoked_at = now
        db.commit()
        raise AppException(
            code="AUTH_REFRESH_EXPIRED",
            message="Refresh token has expired. Please log in again.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            headers=auth_headers,
        )

    user = db.execute(
        select(User).where(User.user_id == token_row.user_id)
    ).scalar_one_or_none()
    if user is None:
        token_row.revoked_at = now
        db.commit()
        raise AppException(
            code="AUTH_USER_NOT_FOUND",
            message="Authenticated user no longer exists.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            headers=auth_headers,
        )

    if not user.is_active:
        token_row.revoked_at = now
        db.commit()
        raise AppException(
            code="AUTH_INACTIVE_ACCOUNT",
            message="User account is deactivated.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    # Rotate: revoke presented token and issue successor in the same family
    auth_response, new_raw_refresh, new_row = _issue_session_tokens(
        db=db,
        user=user,
        ip_address=ip_address,
        user_agent=user_agent,
        settings=cfg,
        family_id=token_row.family_id,
    )
    token_row.revoked_at = now
    token_row.replaced_by_token_id = new_row.token_id
    db.commit()
    return auth_response, new_raw_refresh


def logout_session(
    db: Session,
    raw_refresh_token: str | None,
) -> None:
    """Revoke the presented refresh token if found."""
    if not raw_refresh_token:
        return
    token_digest = hash_token(raw_refresh_token)
    token_row = db.execute(
        select(RefreshToken).where(RefreshToken.token_hash == token_digest)
    ).scalar_one_or_none()
    if token_row is not None and token_row.revoked_at is None:
        token_row.revoked_at = _utcnow()
        _write_audit_log(
            db=db,
            level="INFO",
            message="User logged out and refresh token revoked.",
            user_id=token_row.user_id,
        )
        db.commit()


def create_password_reset_token(
    db: Session,
    email: str,
    settings: Settings | None = None,
) -> str | None:
    """Create a hashed single-use password reset token without leaking user existence."""
    cfg = settings or get_settings()
    normalized_email = email.strip().lower()
    user = db.execute(
        select(User).where(User.email == normalized_email)
    ).scalar_one_or_none()
    if user is None or not user.is_active:
        return None

    raw_reset = generate_opaque_token()
    now = _utcnow()
    reset_row = PasswordResetToken(
        user_id=user.user_id,
        token_hash=hash_token(raw_reset),
        expires_at=now + timedelta(minutes=cfg.password_reset_expire_minutes),
    )
    db.add(reset_row)
    _write_audit_log(
        db=db,
        level="INFO",
        message="Password reset token requested.",
        user_id=user.user_id,
    )
    db.commit()
    return raw_reset


def reset_password_with_token(
    db: Session,
    raw_token: str,
    new_password: str,
) -> None:
    """Consume a valid reset token, update Argon2id password, and revoke active sessions."""
    token_digest = hash_token(raw_token)
    reset_row = db.execute(
        select(PasswordResetToken)
        .where(PasswordResetToken.token_hash == token_digest)
        .with_for_update()
    ).scalar_one_or_none()

    now = _utcnow()
    if (
        reset_row is None
        or reset_row.used_at is not None
        or _as_utc(reset_row.expires_at) <= now
    ):
        raise AppException(
            code="INVALID_RESET_TOKEN",
            message="Password reset token is invalid or has expired.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    user = db.execute(
        select(User).where(User.user_id == reset_row.user_id)
    ).scalar_one_or_none()
    if user is None or not user.is_active:
        raise AppException(
            code="INVALID_RESET_TOKEN",
            message="Password reset token is invalid or has expired.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    user.password_hash = hash_password(new_password)
    reset_row.used_at = now
    db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.user_id == user.user_id,
            RefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )
    _write_audit_log(
        db=db,
        level="INFO",
        message="Password reset completed and active refresh tokens revoked.",
        user_id=user.user_id,
    )
    db.commit()


def update_user_profile(
    db: Session,
    user: User,
    payload: UpdateProfileRequest,
) -> User:
    """Update editable user profile fields."""
    if payload.name is not None:
        user.name = payload.name
    if payload.user_category is not None:
        user.user_category = payload.user_category
    if payload.organization is not None:
        stripped = payload.organization.strip()
        user.organization = stripped if stripped else None
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def change_user_password(
    db: Session,
    user: User,
    payload: ChangePasswordRequest,
) -> None:
    """Verify current password, update Argon2id hash, and revoke active refresh tokens."""
    is_valid, _ = verify_password(payload.current_password, user.password_hash)
    if not is_valid:
        raise AppException(
            code="AUTH_INVALID_CREDENTIALS",
            message="Current password is incorrect.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            headers={"WWW-Authenticate": "Bearer"},
        )

    now = _utcnow()
    user.password_hash = hash_password(payload.new_password)
    db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.user_id == user.user_id,
            RefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )
    _write_audit_log(
        db=db,
        level="INFO",
        message="User changed password and active refresh tokens were revoked.",
        user_id=user.user_id,
    )
    db.commit()
