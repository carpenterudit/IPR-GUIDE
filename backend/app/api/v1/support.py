"""M8.3 Support Center API endpoints (user ticket lifecycle + admin triage)."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin
from app.core.database import get_db
from app.models.user import User
from app.schemas.support import (
    AdminUpdateTicketRequest,
    CreateSupportTicketRequest,
    SupportMessageCreateRequest,
    SupportMessageResponse,
    SupportTicketDetailResponse,
    SupportTicketListResponse,
    TicketCategoryLiteral,
    TicketPriorityLiteral,
    TicketStatusLiteral,
)
from app.services import support_service

router = APIRouter(tags=["Support Center"])


@router.post(
    "/support/tickets",
    response_model=SupportTicketDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new support ticket for the authenticated user",
)
async def create_ticket(
    payload: CreateSupportTicketRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> SupportTicketDetailResponse:
    return support_service.create_support_ticket(
        db=db, current_user=current_user, payload=payload
    )


@router.get(
    "/support/tickets",
    response_model=SupportTicketListResponse,
    status_code=status.HTTP_200_OK,
    summary="List support tickets owned by the authenticated user",
)
async def list_my_tickets(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    status_filter: Annotated[TicketStatusLiteral | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> SupportTicketListResponse:
    return support_service.list_user_support_tickets(
        db=db,
        current_user=current_user,
        status_filter=status_filter,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/support/tickets/{ticket_id}",
    response_model=SupportTicketDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="View support ticket details and conversation messages (owner or admin)",
)
async def get_ticket_detail(
    ticket_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> SupportTicketDetailResponse:
    return support_service.get_support_ticket_detail(
        db=db, ticket_id=ticket_id, current_user=current_user
    )


@router.post(
    "/support/tickets/{ticket_id}/messages",
    response_model=SupportMessageResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Reply to an owned support ticket",
)
async def reply_to_ticket(
    ticket_id: uuid.UUID,
    payload: SupportMessageCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> SupportMessageResponse:
    return support_service.add_ticket_message(
        db=db,
        ticket_id=ticket_id,
        current_user=current_user,
        payload=payload,
        is_admin_endpoint=False,
    )


@router.post(
    "/support/tickets/{ticket_id}/attachments",
    response_model=SupportMessageResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a validated attachment message (.pdf/.docx/.txt) to an owned support ticket",
)
async def upload_ticket_attachment(
    ticket_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    file: UploadFile = File(...),
    body: str | None = Form(default=None),
) -> SupportMessageResponse:
    content = await file.read()
    return support_service.add_ticket_attachment_message(
        db=db,
        ticket_id=ticket_id,
        current_user=current_user,
        original_filename=file.filename,
        declared_mime=file.content_type,
        content=content,
        note_body=body,
    )


@router.get(
    "/admin/support/tickets",
    response_model=SupportTicketListResponse,
    status_code=status.HTTP_200_OK,
    summary="List all support tickets with filtering and pagination (admin only)",
)
async def admin_list_tickets(
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
    status_filter: Annotated[TicketStatusLiteral | None, Query(alias="status")] = None,
    category: Annotated[TicketCategoryLiteral | None, Query()] = None,
    priority: Annotated[TicketPriorityLiteral | None, Query()] = None,
    q: Annotated[str | None, Query(max_length=120)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> SupportTicketListResponse:
    return support_service.list_all_tickets_for_admin(
        db=db,
        status_filter=status_filter,
        category=category,
        priority=priority,
        q=q,
        limit=limit,
        offset=offset,
    )


@router.patch(
    "/admin/support/tickets/{ticket_id}",
    response_model=SupportTicketDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Update ticket status, priority, or admin assignment (admin only)",
)
async def admin_update_ticket(
    ticket_id: uuid.UUID,
    payload: AdminUpdateTicketRequest,
    admin_user: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> SupportTicketDetailResponse:
    return support_service.admin_update_support_ticket(
        db=db, actor=admin_user, ticket_id=ticket_id, payload=payload
    )


@router.post(
    "/admin/support/tickets/{ticket_id}/messages",
    response_model=SupportMessageResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Post an official admin response and optionally update ticket status (admin only)",
)
async def admin_reply_to_ticket(
    ticket_id: uuid.UUID,
    payload: SupportMessageCreateRequest,
    admin_user: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> SupportMessageResponse:
    return support_service.add_ticket_message(
        db=db,
        ticket_id=ticket_id,
        current_user=admin_user,
        payload=payload,
        is_admin_endpoint=True,
    )
