"""Invention management and document-processing orchestration service (M3)."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone

from fastapi import status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.models.invention import Document, Invention
from app.models.system import SystemLog
from app.models.user import User
from app.schemas.invention import (
    DocumentListResponse,
    DocumentResponse,
    InventionCreateRequest,
    InventionListResponse,
    InventionResponse,
    InventionSummaryResponse,
    InventionUpdateRequest,
)
from app.services.document_processor import (
    delete_stored_file,
    extract_text_from_bytes,
    save_upload_to_private_storage,
    validate_upload_bytes,
)
from app.services.report.report_helpers import delete_stored_report_file

logger = logging.getLogger(__name__)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _assert_access(owner_id: uuid.UUID, current_user: User) -> None:
    """Allow access only to the resource owner or an administrator."""
    if owner_id != current_user.user_id and current_user.role != "admin":
        raise AppException(
            code="FORBIDDEN",
            message="You do not have permission to access this resource.",
            status_code=status.HTTP_403_FORBIDDEN,
        )


def rebuild_combined_text(invention: Invention) -> str | None:
    """Assemble unified normalized text from structured invention fields and completed documents."""
    sections: list[str] = []
    if invention.title:
        sections.append(f"Title: {invention.title}")
    if invention.technical_field:
        sections.append(f"Technical Field: {invention.technical_field}")
    if invention.problem_statement:
        sections.append(f"Problem Statement: {invention.problem_statement}")
    if invention.proposed_solution:
        sections.append(f"Proposed Solution: {invention.proposed_solution}")
    if invention.description:
        sections.append(f"Detailed Description: {invention.description}")
    if invention.key_features:
        sections.append("Key Features:\n- " + "\n- ".join(invention.key_features))
    if invention.advantages:
        sections.append(f"Advantages: {invention.advantages}")
    if invention.existing_technology:
        sections.append(f"Existing Technology: {invention.existing_technology}")
    if invention.keywords:
        sections.append("Keywords: " + ", ".join(invention.keywords))

    for doc in invention.documents or []:
        if doc.extraction_status == "completed" and doc.extracted_text:
            sections.append(f"[Document: {doc.file_name}]\n{doc.extracted_text}")

    combined = "\n\n".join(part for part in sections if part.strip()).strip()
    return combined or None


def create_invention(
    db: Session,
    current_user: User,
    payload: InventionCreateRequest,
) -> InventionResponse:
    """Persist a new invention draft or submission inside a transaction."""
    invention = Invention(
        user_id=current_user.user_id,
        title=payload.title,
        technical_field=payload.technical_field.strip() if payload.technical_field else None,
        technical_domain=payload.technical_field.strip() if payload.technical_field else None,
        problem_statement=payload.problem_statement.strip() if payload.problem_statement else None,
        proposed_solution=payload.proposed_solution.strip() if payload.proposed_solution else None,
        description=payload.description.strip() if payload.description else None,
        key_features=payload.key_features,
        advantages=payload.advantages.strip() if payload.advantages else None,
        existing_technology=(
            payload.existing_technology.strip() if payload.existing_technology else None
        ),
        keywords=payload.keywords,
        inventor_info=(
            payload.inventor_info.model_dump(mode="json")
            if payload.inventor_info is not None
            else None
        ),
        status=payload.status,
    )
    invention.extracted_combined_text = rebuild_combined_text(invention)
    db.add(invention)
    db.add(
        SystemLog(
            user_id=current_user.user_id,
            level="INFO",
            module="inventions",
            message=f"Invention created with status '{invention.status}'.",
        )
    )
    db.commit()
    db.refresh(invention)
    return InventionResponse.model_validate(invention)


def list_inventions(
    db: Session,
    current_user: User,
    status_filter: str | None = None,
    search_query: str | None = None,
    include_archived: bool = False,
    limit: int = 20,
    offset: int = 0,
) -> InventionListResponse:
    """List inventions owned by the user (or all users if admin)."""
    filters = []
    if current_user.role != "admin":
        filters.append(Invention.user_id == current_user.user_id)

    if status_filter:
        filters.append(Invention.status == status_filter)
    elif not include_archived:
        filters.append(Invention.status != "archived")

    if search_query and search_query.strip():
        pattern = f"%{search_query.strip()}%"
        filters.append(
            or_(
                Invention.title.ilike(pattern),
                Invention.technical_field.ilike(pattern),
            )
        )

    count_stmt = select(func.count(Invention.invention_id)).where(*filters)
    total = int(db.execute(count_stmt).scalar_one() or 0)

    list_stmt = (
        select(Invention)
        .options(selectinload(Invention.documents))
        .where(*filters)
        .order_by(Invention.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    rows = db.execute(list_stmt).scalars().all()

    items = [
        InventionSummaryResponse(
            invention_id=inv.invention_id,
            user_id=inv.user_id,
            title=inv.title,
            technical_field=inv.technical_field,
            status=inv.status,  # type: ignore[arg-type]
            keywords=inv.keywords,
            document_count=len(inv.documents or []),
            created_at=inv.created_at,
            updated_at=inv.updated_at,
        )
        for inv in rows
    ]
    return InventionListResponse(items=items, total=total, limit=limit, offset=offset)


def get_owned_invention(
    db: Session,
    invention_id: uuid.UUID,
    current_user: User,
) -> Invention:
    """Fetch invention with documents and enforce owner-or-admin access."""
    stmt = (
        select(Invention)
        .options(selectinload(Invention.documents))
        .where(Invention.invention_id == invention_id)
    )
    invention = db.execute(stmt).scalar_one_or_none()
    if invention is None:
        raise AppException(
            code="INVENTION_NOT_FOUND",
            message="Invention not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    _assert_access(invention.user_id, current_user)
    return invention


def get_invention_detail(
    db: Session,
    invention_id: uuid.UUID,
    current_user: User,
) -> InventionResponse:
    """Return full invention detail with attached document metadata."""
    invention = get_owned_invention(db, invention_id, current_user)
    return InventionResponse.model_validate(invention)


def update_invention(
    db: Session,
    invention_id: uuid.UUID,
    current_user: User,
    payload: InventionUpdateRequest,
) -> InventionResponse:
    """Partially update an invention and validate submission readiness."""
    invention = get_owned_invention(db, invention_id, current_user)

    if payload.title is not None:
        invention.title = payload.title
    if payload.technical_field is not None:
        cleaned = payload.technical_field.strip() or None
        invention.technical_field = cleaned
        invention.technical_domain = cleaned
    if payload.problem_statement is not None:
        invention.problem_statement = payload.problem_statement.strip() or None
    if payload.proposed_solution is not None:
        invention.proposed_solution = payload.proposed_solution.strip() or None
    if payload.description is not None:
        invention.description = payload.description.strip() or None
    if payload.key_features is not None:
        invention.key_features = payload.key_features
    if payload.advantages is not None:
        invention.advantages = payload.advantages.strip() or None
    if payload.existing_technology is not None:
        invention.existing_technology = payload.existing_technology.strip() or None
    if payload.keywords is not None:
        invention.keywords = payload.keywords
    if payload.inventor_info is not None:
        invention.inventor_info = payload.inventor_info.model_dump(mode="json")

    if payload.status is not None:
        if payload.status == "submitted":
            text_len = sum(
                len(part.strip())
                for part in (
                    invention.problem_statement or "",
                    invention.proposed_solution or "",
                    invention.description or "",
                )
                if part
            )
            has_completed_doc = any(
                doc.extraction_status == "completed" and doc.extracted_text
                for doc in (invention.documents or [])
            )
            if text_len < 20 and not has_completed_doc:
                raise AppException(
                    code="SUBMISSION_INCOMPLETE",
                    message=(
                        "Submitting an invention requires at least 20 characters of technical "
                        "description or at least one successfully processed document."
                    ),
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                )
        invention.status = payload.status
        invention.archived_at = _utcnow() if payload.status == "archived" else None

    invention.extracted_combined_text = rebuild_combined_text(invention)
    db.add(invention)
    db.commit()
    db.refresh(invention)
    return InventionResponse.model_validate(invention)


def delete_or_archive_invention(
    db: Session,
    invention_id: uuid.UUID,
    current_user: User,
    archive_only: bool = False,
    settings: Settings | None = None,
) -> dict[str, str]:
    """Archive or permanently delete an invention and all stored files."""
    invention = get_owned_invention(db, invention_id, current_user)

    if archive_only:
        invention.status = "archived"
        invention.archived_at = _utcnow()
        db.add(invention)
        db.add(
            SystemLog(
                user_id=current_user.user_id,
                level="INFO",
                module="inventions",
                message="Invention archived.",
            )
        )
        db.commit()
        return {"message": "Invention archived successfully.", "status": "archived"}

    stored_files = [
        (invention.user_id, doc.storage_key) for doc in (invention.documents or [])
    ]
    stored_reports = [
        (rep.user_id, rep.file_key) for rep in (invention.reports or [])
    ]
    db.delete(invention)
    db.add(
        SystemLog(
            user_id=current_user.user_id,
            level="INFO",
            module="inventions",
            message="Invention permanently deleted.",
        )
    )
    db.commit()

    for owner_id, storage_key in stored_files:
        delete_stored_file(user_id=owner_id, storage_key=storage_key, settings=settings)
    for owner_id, report_key in stored_reports:
        delete_stored_report_file(user_id=owner_id, file_key=report_key, settings=settings)

    return {"message": "Invention deleted permanently.", "status": "deleted"}


def upload_and_process_document(
    db: Session,
    invention_id: uuid.UUID,
    current_user: User,
    original_filename: str | None,
    declared_mime: str | None,
    content: bytes,
    settings: Settings | None = None,
) -> DocumentResponse:
    """Validate, store securely, hash, and extract text from an uploaded document."""
    cfg = settings or get_settings()
    invention = get_owned_invention(db, invention_id, current_user)
    validated = validate_upload_bytes(
        original_filename=original_filename,
        declared_mime=declared_mime,
        content=content,
        settings=cfg,
    )

    save_upload_to_private_storage(
        user_id=invention.user_id,
        validated=validated,
        settings=cfg,
    )

    document = Document(
        invention_id=invention.invention_id,
        file_name=validated.safe_filename,
        file_type=validated.file_type,
        mime_type=validated.mime_type,
        file_size_bytes=validated.file_size_bytes,
        sha256_checksum=validated.sha256_checksum,
        storage_key=validated.storage_key,
        extraction_status="processing",
    )
    db.add(document)

    try:
        db.flush()
        extraction = extract_text_from_bytes(validated.file_type, validated.content)
        document.extraction_status = extraction.status
        document.extraction_method = extraction.method
        document.page_count = extraction.page_count
        document.extracted_text = extraction.extracted_text
        document.extraction_error = extraction.error_message

        if extraction.status == "completed":
            # Ensure relationship list sees newly added doc before rebuild
            if document not in invention.documents:
                invention.documents.append(document)
            invention.extracted_combined_text = rebuild_combined_text(invention)

        db.add(
            SystemLog(
                user_id=current_user.user_id,
                level="INFO" if extraction.status == "completed" else "WARNING",
                module="documents",
                message=f"Document '{validated.safe_filename}' processed with status '{extraction.status}'.",
            )
        )
        db.commit()
        db.refresh(document)
    except SQLAlchemyError:
        db.rollback()
        delete_stored_file(
            user_id=invention.user_id,
            storage_key=validated.storage_key,
            settings=cfg,
        )
        raise

    if document.extraction_status == "failed":
        raise AppException(
            code="TEXT_EXTRACTION_FAILED",
            message=document.extraction_error or "Could not extract readable text from document.",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            details={
                "document_id": str(document.document_id),
                "extraction_status": document.extraction_status,
                "sha256_checksum": document.sha256_checksum,
            },
        )

    return DocumentResponse.model_validate(document)


def list_invention_documents(
    db: Session,
    invention_id: uuid.UUID,
    current_user: User,
) -> DocumentListResponse:
    """List all documents attached to an invention (owner or admin)."""
    invention = get_owned_invention(db, invention_id, current_user)
    docs = sorted(
        invention.documents or [],
        key=lambda d: d.uploaded_at or _utcnow(),
        reverse=True,
    )
    items = [DocumentResponse.model_validate(d) for d in docs]
    return DocumentListResponse(items=items, total=len(items))


def get_owned_document(
    db: Session,
    document_id: uuid.UUID,
    current_user: User,
) -> Document:
    """Fetch document with parent invention and enforce owner-or-admin access."""
    stmt = (
        select(Document)
        .options(selectinload(Document.invention).selectinload(Invention.documents))
        .where(Document.document_id == document_id)
    )
    document = db.execute(stmt).scalar_one_or_none()
    if document is None or document.invention is None:
        raise AppException(
            code="DOCUMENT_NOT_FOUND",
            message="Document not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    _assert_access(document.invention.user_id, current_user)
    return document


def get_document_detail(
    db: Session,
    document_id: uuid.UUID,
    current_user: User,
) -> DocumentResponse:
    """Return document metadata and extracted text without leaking server paths."""
    document = get_owned_document(db, document_id, current_user)
    return DocumentResponse.model_validate(document)


def delete_document(
    db: Session,
    document_id: uuid.UUID,
    current_user: User,
    settings: Settings | None = None,
) -> dict[str, str]:
    """Delete document record from PostgreSQL, rebuild combined text, and delete disk file."""
    document = get_owned_document(db, document_id, current_user)
    invention = document.invention
    owner_id = invention.user_id
    storage_key = document.storage_key

    if document in invention.documents:
        invention.documents.remove(document)
    db.delete(document)
    invention.extracted_combined_text = rebuild_combined_text(invention)
    db.add(
        SystemLog(
            user_id=current_user.user_id,
            level="INFO",
            module="documents",
            message="Document deleted.",
        )
    )
    db.commit()

    delete_stored_file(user_id=owner_id, storage_key=storage_key, settings=settings)
    return {"message": "Document deleted successfully."}
