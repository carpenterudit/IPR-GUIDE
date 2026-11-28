"""Authenticated user profile endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.auth import (
    ChangePasswordRequest,
    MessageResponse,
    UpdateProfileRequest,
    UserPublicResponse,
)
from app.services import auth_service

router = APIRouter(prefix="/users", tags=["Users"])


@router.get(
    "/me",
    response_model=UserPublicResponse,
    status_code=status.HTTP_200_OK,
    summary="Get current authenticated user profile",
)
async def get_profile(
    current_user: Annotated[User, Depends(get_current_user)],
) -> UserPublicResponse:
    return UserPublicResponse.model_validate(current_user)


@router.patch(
    "/me",
    response_model=UserPublicResponse,
    status_code=status.HTTP_200_OK,
    summary="Update current user's profile",
)
async def update_profile(
    payload: UpdateProfileRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> UserPublicResponse:
    updated = auth_service.update_user_profile(db=db, user=current_user, payload=payload)
    return UserPublicResponse.model_validate(updated)


@router.post(
    "/me/change-password",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Change current user's password and revoke active refresh sessions",
)
async def change_password(
    payload: ChangePasswordRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> MessageResponse:
    auth_service.change_user_password(db=db, user=current_user, payload=payload)
    return MessageResponse(message="Password changed successfully.")
