"""Pydantic schemas for M1 & M2 endpoints."""

from app.schemas.auth import (
    AuthTokenResponse,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    ResetPasswordRequest,
    UpdateProfileRequest,
    UserPublicResponse,
)
from app.schemas.health import HealthResponse, RootResponse

__all__ = [
    "AuthTokenResponse",
    "ChangePasswordRequest",
    "ForgotPasswordRequest",
    "HealthResponse",
    "LoginRequest",
    "MessageResponse",
    "RegisterRequest",
    "ResetPasswordRequest",
    "RootResponse",
    "UpdateProfileRequest",
    "UserPublicResponse",
]
