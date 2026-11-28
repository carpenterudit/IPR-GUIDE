"""Invention submission CRUD and nested document endpoints (M3)."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import AppException
from app.models.user import User
from app.schemas.invention import (
    DocumentListResponse,
    DocumentResponse,
    InventionCreateRequest,
    InventionListResponse,
    InventionResponse,
    InventionStatus,
    InventionUpdateRequest,
)
from app.services import invention_service

router = APIRouter(prefix="/inventions", tags=["Inventions"])


@router.post(
    "",
    response_model=InventionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an invention draft or submission",
)
async def create_invention(
    payload: InventionCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> InventionResponse:
    return invention_service.create_invention(db=db, current_user=current_user, payload=payload)


@router.get(
    "",
    response_model=InventionListResponse,
    status_code=status.HTTP_200_OK,
    summary="List authenticated user's inventions (or all for admin)",
)
async def list_inventions(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    status_filter: Annotated[InventionStatus | None, Query(alias="status")] = None,
    q: Annotated[str | None, Query(max_length=120)] = None,
    include_archived: Annotated[bool, Query()] = False,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> InventionListResponse:
    return invention_service.list_inventions(
        db=db,
        current_user=current_user,
        status_filter=status_filter,
        search_query=q,
        include_archived=include_archived,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{invention_id}",
    response_model=InventionResponse,
    status_code=status.HTTP_200_OK,
    summary="Get invention details and attached documents",
)
async def get_invention(
    invention_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> InventionResponse:
    return invention_service.get_invention_detail(
        db=db, invention_id=invention_id, current_user=current_user
    )


@router.patch(
    "/{invention_id}",
    response_model=InventionResponse,
    status_code=status.HTTP_200_OK,
    summary="Update invention fields or submission status",
)
async def update_invention(
    invention_id: uuid.UUID,
    payload: InventionUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> InventionResponse:
    return invention_service.update_invention(
        db=db, invention_id=invention_id, current_user=current_user, payload=payload
    )


@router.delete(
    "/{invention_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete permanently (default) or archive (?archive=true) an invention",
)
async def delete_invention(
    invention_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    archive: Annotated[bool, Query()] = False,
) -> dict[str, str]:
    return invention_service.delete_or_archive_invention(
        db=db,
        invention_id=invention_id,
        current_user=current_user,
        archive_only=archive,
    )


@router.post(
    "/{invention_id}/documents",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and extract text from a PDF, DOCX, or TXT invention document",
)
async def upload_invention_document(
    invention_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    file: UploadFile = File(...),
) -> DocumentResponse:
    settings = get_settings()
    # Read in bounded chunks (+1 byte) so oversized uploads fail early without exhausting memory
    max_bytes = settings.max_upload_bytes
    chunks: list[bytes] = []
    total_read = 0
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        total_read += len(chunk)
        if total_read > max_bytes:
            raise AppException(
                code="FILE_TOO_LARGE",
                message=f"File size exceeds the maximum limit of {settings.max_upload_mb} MB.",
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                details={"max_size_mb": settings.max_upload_mb},
            )
        chunks.append(chunk)
    content = b"".join(chunks)

    return invention_service.upload_and_process_document(
        db=db,
        invention_id=invention_id,
        current_user=current_user,
        original_filename=file.filename,
        declared_mime=file.content_type,
        content=content,
        settings=settings,
    )


@router.get(
    "/{invention_id}/documents",
    response_model=DocumentListResponse,
    status_code=status.HTTP_200_OK,
    summary="List documents attached to an invention",
)
async def list_invention_documents(
    invention_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> DocumentListResponse:
    return invention_service.list_invention_documents(
        db=db, invention_id=invention_id, current_user=current_user
    )
