"""M8.3 Support Center service: ticket lifecycle, ownership isolation, safe attachments, and admin triage."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.models.m8 import SupportTicket, SupportTicketMessage
from app.models.user import User
from app.schemas.support import (
    AdminUpdateTicketRequest,
    CreateSupportTicketRequest,
    SupportMessageCreateRequest,
    SupportMessageResponse,
    SupportTicketDetailResponse,
    SupportTicketListResponse,
    SupportTicketSummary,
)
from app.services.admin_service import record_admin_activity
from app.services.document_processor import (
    save_upload_to_private_storage,
    validate_upload_bytes,
)
from app.services.invention_service import _assert_access


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _message_to_response(msg: SupportTicketMessage) -> SupportMessageResponse:
    return SupportMessageResponse(
        message_id=msg.message_id,
        ticket_id=msg.ticket_id,
        sender_user_id=msg.sender_user_id,
        sender_name=msg.sender.name if msg.sender else None,
        sender_role=msg.sender_role,  # type: ignore[arg-type]
        body=msg.body,
        attachment_file_name=msg.attachment_file_name,
        attachment_mime_type=msg.attachment_mime_type,
        attachment_size_bytes=msg.attachment_size_bytes,
        created_at=msg.created_at,
    )


def _ticket_to_summary(ticket: SupportTicket) -> SupportTicketSummary:
    return SupportTicketSummary(
        ticket_id=ticket.ticket_id,
        ticket_number=ticket.ticket_number,
        user_id=ticket.user_id,
        user_name=ticket.user.name if ticket.user else None,
        user_email=ticket.user.email if ticket.user else None,
        assigned_admin_id=ticket.assigned_admin_id,
        assigned_admin_name=(ticket.assigned_admin.name if ticket.assigned_admin else None),
        subject=ticket.subject,
        description=ticket.description,
        category=ticket.category,  # type: ignore[arg-type]
        priority=ticket.priority,  # type: ignore[arg-type]
        status=ticket.status,  # type: ignore[arg-type]
        message_count=len(ticket.messages or []),
        created_at=ticket.created_at,
        updated_at=ticket.updated_at,
        resolved_at=ticket.resolved_at,
    )


def _ticket_to_detail(ticket: SupportTicket) -> SupportTicketDetailResponse:
    summary = _ticket_to_summary(ticket)
    ordered = sorted(
        list(ticket.messages or []),
        key=lambda m: (m.created_at or _utcnow()),
    )
    return SupportTicketDetailResponse(
        **summary.model_dump(),
        messages=[_message_to_response(m) for m in ordered],
    )


def create_support_ticket(
    db: Session,
    *,
    current_user: User,
    payload: CreateSupportTicketRequest,
) -> SupportTicketDetailResponse:
    """Create a support ticket owned by current_user with initial conversation entry."""
    now = _utcnow()
    ticket_number = f"TKT-{uuid.uuid4().hex[:8].upper()}"
    ticket = SupportTicket(
        ticket_number=ticket_number,
        user_id=current_user.user_id,
        subject=payload.subject,
        description=payload.description,
        category=payload.category,
        priority=payload.priority,
        status="Open",
        created_at=now,
        updated_at=now,
    )
    ticket.user = current_user
    db.add(ticket)
    db.flush()

    first_msg = SupportTicketMessage(
        ticket_id=ticket.ticket_id,
        sender_user_id=current_user.user_id,
        sender_role="admin" if current_user.role == "admin" else "user",
        body=payload.description,
        created_at=now,
    )
    first_msg.sender = current_user
    db.add(first_msg)
    ticket.messages = [first_msg]

    db.commit()
    db.refresh(ticket)
    return _ticket_to_detail(ticket)


def list_user_support_tickets(
    db: Session,
    *,
    current_user: User,
    status_filter: str | None = None,
    limit: int = 25,
    offset: int = 0,
) -> SupportTicketListResponse:
    """List support tickets owned solely by current_user."""
    stmt = (
        select(SupportTicket)
        .options(
            selectinload(SupportTicket.user),
            selectinload(SupportTicket.assigned_admin),
            selectinload(SupportTicket.messages),
        )
        .where(SupportTicket.user_id == current_user.user_id)
    )
    count_stmt = select(func.count(SupportTicket.ticket_id)).where(
        SupportTicket.user_id == current_user.user_id
    )
    if status_filter and status_filter.strip():
        stmt = stmt.where(SupportTicket.status == status_filter.strip())
        count_stmt = count_stmt.where(SupportTicket.status == status_filter.strip())

    total = int(db.execute(count_stmt).scalar_one_or_none() or 0)
    rows = db.execute(
        stmt.order_by(SupportTicket.created_at.desc()).offset(offset).limit(limit)
    ).scalars().all()

    return SupportTicketListResponse(
        items=[_ticket_to_summary(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


def _get_ticket_with_access(
    db: Session, ticket_id: uuid.UUID, current_user: User
) -> SupportTicket:
    ticket = db.execute(
        select(SupportTicket)
        .options(
            selectinload(SupportTicket.user),
            selectinload(SupportTicket.assigned_admin),
            selectinload(SupportTicket.messages).selectinload(
                SupportTicketMessage.sender
            ),
        )
        .where(SupportTicket.ticket_id == ticket_id)
    ).scalar_one_or_none()
    if ticket is None:
        raise AppException(
            code="TICKET_NOT_FOUND",
            message="Support ticket not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    _assert_access(ticket.user_id, current_user)
    return ticket


def get_support_ticket_detail(
    db: Session, *, ticket_id: uuid.UUID, current_user: User
) -> SupportTicketDetailResponse:
    """Retrieve a ticket and conversation history after strict owner/admin check."""
    ticket = _get_ticket_with_access(db, ticket_id, current_user)
    return _ticket_to_detail(ticket)


def add_ticket_message(
    db: Session,
    *,
    ticket_id: uuid.UUID,
    current_user: User,
    payload: SupportMessageCreateRequest,
    is_admin_endpoint: bool = False,
) -> SupportMessageResponse:
    """Post a reply on a support ticket; logs admin replies in AdminActivityLog."""
    ticket = _get_ticket_with_access(db, ticket_id, current_user)
    now = _utcnow()
    sender_role = "admin" if (is_admin_endpoint and current_user.role == "admin") else "user"

    msg = SupportTicketMessage(
        ticket_id=ticket.ticket_id,
        sender_user_id=current_user.user_id,
        sender_role=sender_role,
        body=payload.body,
        created_at=now,
    )
    msg.sender = current_user
    db.add(msg)

    if is_admin_endpoint and current_user.role == "admin":
        if payload.status:
            ticket.status = payload.status
            if payload.status in {"Resolved", "Closed"}:
                ticket.resolved_at = now
        elif ticket.status == "Open":
            ticket.status = "In Progress"
        record_admin_activity(
            db,
            actor=current_user,
            action="support_ticket_replied",
            target_type="support_ticket",
            target_id=str(ticket.ticket_id),
            summary=f"Admin replied to ticket {ticket.ticket_number} (status='{ticket.status}').",
            details_json={"status": ticket.status},
        )
    elif ticket.status == "Waiting for User":
        ticket.status = "Open"

    ticket.updated_at = now
    db.add(ticket)
    db.commit()
    db.refresh(msg)
    return _message_to_response(msg)


def add_ticket_attachment_message(
    db: Session,
    *,
    ticket_id: uuid.UUID,
    current_user: User,
    original_filename: str | None,
    declared_mime: str | None,
    content: bytes,
    note_body: str | None = None,
    settings: Settings | None = None,
) -> SupportMessageResponse:
    """Validate and safely store a ticket attachment outside web roots."""
    cfg = settings or get_settings()
    ticket = _get_ticket_with_access(db, ticket_id, current_user)
    validated = validate_upload_bytes(
        original_filename=original_filename,
        declared_mime=declared_mime,
        content=content,
        settings=cfg,
    )
    save_upload_to_private_storage(
        user_id=ticket.user_id, validated=validated, settings=cfg
    )

    now = _utcnow()
    msg = SupportTicketMessage(
        ticket_id=ticket.ticket_id,
        sender_user_id=current_user.user_id,
        sender_role="admin" if current_user.role == "admin" else "user",
        body=(note_body.strip() if note_body and note_body.strip() else f"Uploaded attachment: {validated.safe_filename}"),
        attachment_file_name=validated.safe_filename,
        attachment_storage_key=validated.storage_key,
        attachment_mime_type=validated.mime_type,
        attachment_size_bytes=validated.file_size_bytes,
        created_at=now,
    )
    msg.sender = current_user
    db.add(msg)
    ticket.updated_at = now
    db.add(ticket)
    db.commit()
    db.refresh(msg)
    return _message_to_response(msg)


def list_all_tickets_for_admin(
    db: Session,
    *,
    status_filter: str | None = None,
    category: str | None = None,
    priority: str | None = None,
    q: str | None = None,
    limit: int = 30,
    offset: int = 0,
) -> SupportTicketListResponse:
    """List all user support tickets for admin triage with filters and pagination."""
    stmt = select(SupportTicket).options(
        selectinload(SupportTicket.user),
        selectinload(SupportTicket.assigned_admin),
        selectinload(SupportTicket.messages),
    )
    count_stmt = select(func.count(SupportTicket.ticket_id))

    if status_filter and status_filter.strip():
        stmt = stmt.where(SupportTicket.status == status_filter.strip())
        count_stmt = count_stmt.where(SupportTicket.status == status_filter.strip())
    if category and category.strip():
        stmt = stmt.where(SupportTicket.category == category.strip())
        count_stmt = count_stmt.where(SupportTicket.category == category.strip())
    if priority and priority.strip():
        stmt = stmt.where(SupportTicket.priority == priority.strip())
        count_stmt = count_stmt.where(SupportTicket.priority == priority.strip())
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        cond = or_(
            SupportTicket.subject.ilike(pattern),
            SupportTicket.ticket_number.ilike(pattern),
        )
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    total = int(db.execute(count_stmt).scalar_one_or_none() or 0)
    rows = db.execute(
        stmt.order_by(SupportTicket.created_at.desc()).offset(offset).limit(limit)
    ).scalars().all()

    return SupportTicketListResponse(
        items=[_ticket_to_summary(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


def admin_update_support_ticket(
    db: Session,
    *,
    actor: User,
    ticket_id: uuid.UUID,
    payload: AdminUpdateTicketRequest,
) -> SupportTicketDetailResponse:
    """Update ticket status, priority, or assigned admin and record an audit log."""
    ticket = db.execute(
        select(SupportTicket)
        .options(
            selectinload(SupportTicket.user),
            selectinload(SupportTicket.assigned_admin),
            selectinload(SupportTicket.messages).selectinload(
                SupportTicketMessage.sender
            ),
        )
        .where(SupportTicket.ticket_id == ticket_id)
    ).scalar_one_or_none()
    if ticket is None:
        raise AppException(
            code="TICKET_NOT_FOUND",
            message="Support ticket not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    changes: dict[str, object] = {}
    if payload.status is not None and payload.status != ticket.status:
        changes["old_status"] = ticket.status
        changes["new_status"] = payload.status
        ticket.status = payload.status
        if payload.status in {"Resolved", "Closed"}:
            ticket.resolved_at = _utcnow()
        else:
            ticket.resolved_at = None

    if payload.priority is not None and payload.priority != ticket.priority:
        changes["old_priority"] = ticket.priority
        changes["new_priority"] = payload.priority
        ticket.priority = payload.priority

    if payload.assigned_admin_id is not None:
        assignee = db.execute(
            select(User).where(User.user_id == payload.assigned_admin_id)
        ).scalar_one_or_none()
        if assignee is None or assignee.role != "admin" or not assignee.is_active:
            raise AppException(
                code="INVALID_ADMIN_ASSIGNEE",
                message="Assigned user must be an active administrator.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        ticket.assigned_admin_id = assignee.user_id
        ticket.assigned_admin = assignee
        changes["assigned_admin_email"] = assignee.email

    ticket.updated_at = _utcnow()
    db.add(ticket)
    record_admin_activity(
        db,
        actor=actor,
        action="support_ticket_updated",
        target_type="support_ticket",
        target_id=str(ticket.ticket_id),
        summary=f"Updated ticket {ticket.ticket_number}: {changes or 'verified'}",
        details_json=changes or {"status": ticket.status},
    )
    db.commit()
    db.refresh(ticket)
    return _ticket_to_detail(ticket)
