"""M7 PDF Report generation, metadata, download, and deletion endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Body, Depends, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.report import (
    GenerateReportRequest,
    GlobalReportListResponse,
    ReportDeleteResponse,
    ReportListResponse,
    ReportMetadataResponse,
)
from app.services import report_service

router = APIRouter(tags=["PDF Reports"])


@router.get(
    "/reports",
    response_model=GlobalReportListResponse,
    status_code=status.HTTP_200_OK,
    summary="List authenticated user's generated PDF reports across inventions (My Reports)",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Forbidden cross-user access requested"},
        404: {"description": "Filtered invention not found"},
    },
)
async def list_my_reports(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    invention_id: Annotated[uuid.UUID | None, Query()] = None,
    q: Annotated[str | None, Query(max_length=120)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    all_users: Annotated[bool, Query()] = False,
) -> GlobalReportListResponse:
    return report_service.list_user_reports(
        db=db,
        current_user=current_user,
        invention_id=invention_id,
        q=q,
        limit=limit,
        offset=offset,
        all_users=all_users,
    )


@router.post(
    "/inventions/{invention_id}/reports",
    response_model=ReportMetadataResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate a professional preliminary IPR PDF report for an invention",
)
async def generate_report(
    invention_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    payload: GenerateReportRequest | None = Body(default=None),
) -> ReportMetadataResponse:
    return report_service.generate_invention_report(
        db=db,
        invention_id=invention_id,
        current_user=current_user,
        payload=payload,
    )


@router.get(
    "/inventions/{invention_id}/reports",
    response_model=ReportListResponse,
    status_code=status.HTTP_200_OK,
    summary="List PDF reports belonging to the invention",
)
async def list_invention_reports(
    invention_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ReportListResponse:
    return report_service.list_invention_reports(
        db=db,
        invention_id=invention_id,
        current_user=current_user,
    )


@router.get(
    "/reports/{report_id}",
    response_model=ReportMetadataResponse,
    status_code=status.HTTP_200_OK,
    summary="Get metadata for a generated PDF report",
)
async def get_report(
    report_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ReportMetadataResponse:
    return report_service.get_report_metadata(
        db=db,
        report_id=report_id,
        current_user=current_user,
    )


@router.get(
    "/reports/{report_id}/download",
    status_code=status.HTTP_200_OK,
    summary="Download the private generated PDF report",
)
async def download_report(
    report_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> FileResponse:
    file_path, download_name, mime_type = report_service.prepare_report_download(
        db=db,
        report_id=report_id,
        current_user=current_user,
    )
    return FileResponse(
        path=str(file_path),
        media_type=mime_type,
        filename=download_name,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


@router.delete(
    "/reports/{report_id}",
    response_model=ReportDeleteResponse,
    status_code=status.HTTP_200_OK,
    summary="Delete a generated PDF report and remove its private stored file",
)
async def delete_report(
    report_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ReportDeleteResponse:
    return report_service.delete_report(
        db=db,
        report_id=report_id,
        current_user=current_user,
    )
