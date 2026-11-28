"""Authentication endpoints with JWT access tokens, rotating HttpOnly refresh cookies, and Sliding Window Rate Limiting."""

from __future__ import annotations

from typing import Annotated

import anyio
from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.models.system import SystemLog
from app.models.user import User
from app.schemas.auth import (
    AuthTokenResponse,
    ForgotPasswordRequest,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    ResetPasswordRequest,
    UserPublicResponse,
)
from app.services import auth_service, email_service
from app.services.rate_limiter import RateLimitRule, extract_client_ip, rate_limiter

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _set_refresh_cookie(response: Response, raw_refresh_token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=raw_refresh_token,
        max_age=settings.refresh_token_expire_days * 86400,
        httponly=True,
        secure=settings.refresh_cookie_secure,
        samesite=settings.refresh_cookie_samesite,
        path=f"{settings.api_v1_prefix}/auth",
    )


def _clear_refresh_cookie(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(
        key=settings.refresh_cookie_name,
        path=f"{settings.api_v1_prefix}/auth",
        httponly=True,
        secure=settings.refresh_cookie_secure,
        samesite=settings.refresh_cookie_samesite,
    )


@router.post(
    "/register",
    response_model=AuthTokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
)
async def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
) -> AuthTokenResponse:
    settings = get_settings()
    await rate_limiter.enforce(
        request=request,
        response=response,
        db=db,
        endpoint="auth_register",
        rules=[
            RateLimitRule(
                scope_type="ip",
                limit=settings.rate_limit_register_ip_max,
                window_seconds=settings.rate_limit_register_ip_window_sec,
            )
        ],
        settings=settings,
    )

    auth_response, raw_refresh = auth_service.register_user(
        db=db,
        payload=payload,
        ip_address=extract_client_ip(request),
        user_agent=request.headers.get("User-Agent"),
        settings=settings,
    )
    _set_refresh_cookie(response, raw_refresh)
    return auth_response


@router.post(
    "/login",
    response_model=AuthTokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticate user and issue JWT + rotating refresh cookie",
)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
) -> AuthTokenResponse:
    settings = get_settings()
    await rate_limiter.enforce(
        request=request,
        response=response,
        db=db,
        endpoint="auth_login",
        rules=[
            RateLimitRule(
                scope_type="ip",
                limit=settings.rate_limit_login_ip_max,
                window_seconds=settings.rate_limit_login_ip_window_sec,
            ),
            RateLimitRule(
                scope_type="account",
                limit=settings.rate_limit_login_acct_max,
                window_seconds=settings.rate_limit_login_acct_window_sec,
            ),
        ],
        account_email=str(payload.email),
        settings=settings,
    )

    auth_response, raw_refresh = auth_service.authenticate_user(
        db=db,
        payload=payload,
        ip_address=extract_client_ip(request),
        user_agent=request.headers.get("User-Agent"),
        settings=settings,
    )
    _set_refresh_cookie(response, raw_refresh)
    return auth_response


@router.post(
    "/refresh",
    response_model=AuthTokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Rotate refresh token cookie and issue a fresh JWT access token",
)
async def refresh_token(
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
) -> AuthTokenResponse:
    settings = get_settings()
    await rate_limiter.enforce(
        request=request,
        response=response,
        db=db,
        endpoint="auth_refresh",
        rules=[
            RateLimitRule(
                scope_type="ip",
                limit=settings.rate_limit_refresh_ip_max,
                window_seconds=settings.rate_limit_refresh_ip_window_sec,
            )
        ],
        settings=settings,
    )

    raw_cookie = request.cookies.get(settings.refresh_cookie_name)
    try:
        auth_response, new_raw_refresh = auth_service.refresh_session(
            db=db,
            raw_refresh_token=raw_cookie,
            ip_address=extract_client_ip(request),
            user_agent=request.headers.get("User-Agent"),
            settings=settings,
        )
    except Exception:
        _clear_refresh_cookie(response)
        raise

    _set_refresh_cookie(response, new_raw_refresh)
    return auth_response


@router.post(
    "/logout",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Revoke active refresh token and clear session cookie",
)
async def logout(
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
) -> MessageResponse:
    settings = get_settings()
    raw_cookie = request.cookies.get(settings.refresh_cookie_name)
    auth_service.logout_session(db=db, raw_refresh_token=raw_cookie)
    _clear_refresh_cookie(response)
    return MessageResponse(message="Logged out successfully.")


@router.get(
    "/me",
    response_model=UserPublicResponse,
    status_code=status.HTTP_200_OK,
    summary="Get current authenticated user profile",
)
async def get_auth_me(
    current_user: Annotated[User, Depends(get_current_user)],
) -> UserPublicResponse:
    return UserPublicResponse.model_validate(current_user)


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Request a password reset token (rate-limited, non-enumerating)",
)
async def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
) -> MessageResponse:
    settings = get_settings()
    await rate_limiter.enforce(
        request=request,
        response=response,
        db=db,
        endpoint="auth_forgot_password",
        rules=[
            RateLimitRule(
                scope_type="ip",
                limit=settings.rate_limit_reset_ip_max,
                window_seconds=settings.rate_limit_reset_ip_window_sec,
            ),
            RateLimitRule(
                scope_type="account",
                limit=settings.rate_limit_reset_acct_max,
                window_seconds=settings.rate_limit_reset_acct_window_sec,
            ),
        ],
        account_email=str(payload.email),
        settings=settings,
    )

    raw_reset = auth_service.create_password_reset_token(
        db=db,
        email=str(payload.email),
        settings=settings,
    )
    if raw_reset is not None:
        delivery = await anyio.to_thread.run_sync(
            email_service.send_password_reset_email,
            str(payload.email),
            raw_reset,
            settings,
        )
        if not delivery.sent and delivery.mode in {"failed", "misconfigured"}:
            db.add(
                SystemLog(
                    level="WARNING",
                    module="auth",
                    message=(
                        f"Password reset email dispatch ({delivery.mode}): {delivery.detail}"
                    ),
                )
            )
            db.commit()
    return MessageResponse(
        message="If an active account exists for this email, password reset instructions have been issued."
    )


@router.post(
    "/reset-password",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Reset password using a single-use reset token",
)
async def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
) -> MessageResponse:
    settings = get_settings()
    await rate_limiter.enforce(
        request=request,
        response=response,
        db=db,
        endpoint="auth_reset_password",
        rules=[
            RateLimitRule(
                scope_type="ip",
                limit=settings.rate_limit_reset_ip_max,
                window_seconds=settings.rate_limit_reset_ip_window_sec,
            )
        ],
        settings=settings,
    )

    auth_service.reset_password_with_token(
        db=db,
        raw_token=payload.token,
        new_password=payload.new_password,
    )
    return MessageResponse(message="Password has been reset successfully.")
