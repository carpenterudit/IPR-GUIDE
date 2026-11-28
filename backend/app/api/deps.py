"""FastAPI authentication and RBAC dependencies."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import Depends, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import AppException
from app.core.security import decode_access_token
from app.models.user import User

_bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    """Validate Bearer JWT and return the active authenticated User."""
    auth_headers = {"WWW-Authenticate": "Bearer"}
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AppException(
            code="AUTH_REQUIRED",
            message="Authentication credentials were not provided.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            headers=auth_headers,
        )

    payload = decode_access_token(credentials.credentials)
    raw_sub = payload.get("sub")
    try:
        user_id = uuid.UUID(str(raw_sub))
    except (ValueError, TypeError) as exc:
        raise AppException(
            code="AUTH_INVALID_TOKEN",
            message="Invalid authentication subject.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            headers=auth_headers,
        ) from exc

    user = db.execute(select(User).where(User.user_id == user_id)).scalar_one_or_none()
    if user is None:
        raise AppException(
            code="AUTH_USER_NOT_FOUND",
            message="Authenticated user no longer exists.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            headers=auth_headers,
        )

    if not user.is_active:
        raise AppException(
            code="AUTH_INACTIVE_ACCOUNT",
            message="User account is deactivated.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    return user


def require_admin(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    """Enforce administrator RBAC role."""
    if current_user.role != "admin":
        raise AppException(
            code="FORBIDDEN",
            message="Administrator privileges are required for this action.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return current_user
