"""M7 PDF Report orchestration, private disk storage, RBAC retrieval, and deletion service."""

from __future__ import annotations

import logging
import re
import uuid
from pathlib import Path

from fastapi import status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.models.analysis import Report
from app.models.invention import Invention
from app.models.system import SystemLog
from app.models.user import User
from app.schemas.report import (
    REPORT_LEGAL_DISCLAIMER,
    GenerateReportRequest,
    GlobalReportListResponse,
    PreviewMode,
    ReportDeleteResponse,
    ReportListResponse,
    ReportMetadataResponse,
    ReportPreviewKeyValue,
    ReportPreviewSection,
    ReportPreviewTable,
    ReportSectionAvailability,
)
from app.services.invention_service import _assert_access, get_owned_invention
from app.services.report.pdf_generator import generate_report_pdf_bytes
from app.services.report.report_data_service import build_report_data_bundle
from app.services.report.report_helpers import (
    delete_stored_report_file,
    resolve_private_report_path,
    sanitize_download_filename,
    write_pdf_bytes_atomically,
)

logger = logging.getLogger(__name__)


_HTML_TAG_RE = re.compile(r"<[^>]+>")
_CANONICAL_SECTION_ORDER: list[tuple[str, str, str]] = [
    ("cover", "A", "Cover & Report Information"),
    ("executive_summary", "B", "Executive Summary"),
    ("invention_details", "C", "Invention Details"),
    ("ai_feature_analysis", "D", "AI Feature Analysis"),
    ("prior_art_discovery", "E", "Prior Art Discovery"),
    ("similarity_comparison", "F", "Similarity Comparison"),
    ("technical_gaps", "G", "Technical Gaps"),
    ("recommendations", "H", "Recommendations"),
    ("methodology", "I", "Methodology"),
    ("references", "J", "References"),
    ("legal_disclaimer", "K", "Legal Disclaimer"),
]


def _sanitize_text(raw: object) -> str:
    text_val = "" if raw is None else str(raw)
    no_tags = _HTML_TAG_RE.sub("", text_val)
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", no_tags).strip()


def _sanitize_stored_sections(raw_sections: list[dict[str, Any]]) -> list[ReportPreviewSection]:
    """Sanitize structured snapshot sections and enforce canonical A-K ordering."""
    by_key: dict[str, ReportPreviewSection] = {}
    extra: list[ReportPreviewSection] = []

    for entry in raw_sections:
        if not isinstance(entry, dict):
            continue
        key = _sanitize_text(entry.get("key")) or "section"
        code = _sanitize_text(entry.get("code")) or ""
        title = _sanitize_text(entry.get("title")) or key.replace("_", " ").title()
        available = bool(entry.get("available", True))
        summary = _sanitize_text(entry.get("summary")) or None
        paragraphs = [
            _sanitize_text(p) for p in (entry.get("paragraphs") or []) if _sanitize_text(p)
        ]
        key_values = [
            ReportPreviewKeyValue(
                label=_sanitize_text(kv.get("label")),
                value=_sanitize_text(kv.get("value")),
            )
            for kv in (entry.get("key_values") or [])
            if isinstance(kv, dict) and _sanitize_text(kv.get("label"))
        ]
        bullets = [
            _sanitize_text(b) for b in (entry.get("bullets") or []) if _sanitize_text(b)
        ]
        raw_table = entry.get("table")
        table_obj: ReportPreviewTable | None = None
        if isinstance(raw_table, dict):
            cols = [_sanitize_text(c) for c in (raw_table.get("columns") or [])]
            rows = [
                [_sanitize_text(cell) for cell in r]
                for r in (raw_table.get("rows") or [])
                if isinstance(r, list)
            ]
            if cols or rows:
                table_obj = ReportPreviewTable(columns=cols, rows=rows)
        empty_reason = _sanitize_text(entry.get("empty_reason")) or None

        section_model = ReportPreviewSection(
            key=key,
            code=code,
            title=title,
            available=available,
            summary=summary,
            paragraphs=paragraphs,
            key_values=key_values,
            bullets=bullets,
            table=table_obj,
            empty_reason=empty_reason,
        )
        if any(k == key for k, _, _ in _CANONICAL_SECTION_ORDER):
            by_key[key] = section_model
        else:
            extra.append(section_model)

    ordered: list[ReportPreviewSection] = []
    for key, _, _ in _CANONICAL_SECTION_ORDER:
        if key in by_key:
            ordered.append(by_key[key])
    ordered.extend(extra)
    return ordered


def _build_preview_payload(row: Report) -> tuple[bool, PreviewMode, list[ReportPreviewSection]]:
    """Build sanitized preview sections strictly from persisted report snapshot/metadata."""
    snapshot = dict(row.report_snapshot or {}) if isinstance(row.report_snapshot, dict) else {}
    raw_sections = snapshot.get("sections")

    if isinstance(raw_sections, list) and len(raw_sections) > 0:
        sanitized = _sanitize_stored_sections(raw_sections)
        if sanitized:
            return True, "full_snapshot", sanitized

    inv_title = _sanitize_text(
        snapshot.get("invention_title")
        or (row.invention.title if row.invention is not None else "")
    )
    av_raw = snapshot.get("sections_available")
    is_legacy = isinstance(av_raw, dict) or any(
        k in snapshot for k in ("feature_count", "sources_count", "comparisons_count")
    )

    cover_kv = [
        ReportPreviewKeyValue(label="Report Title", value=_sanitize_text(row.report_title)),
        ReportPreviewKeyValue(label="Version", value=f"v{row.report_version}"),
        ReportPreviewKeyValue(label="Status", value=_sanitize_text(row.generation_status)),
        ReportPreviewKeyValue(label="Generated At", value=row.generated_at.isoformat()),
    ]
    if inv_title:
        cover_kv.append(ReportPreviewKeyValue(label="Invention", value=inv_title))
    if row.page_count is not None:
        cover_kv.append(ReportPreviewKeyValue(label="Pages", value=str(row.page_count)))

    sections: list[ReportPreviewSection] = []
    if is_legacy:
        legacy_msg = (
            "Detailed section text was not stored in this legacy report snapshot. "
            "Download the original PDF file to inspect the full formatted content."
        )
        exec_kv: list[ReportPreviewKeyValue] = []
        for field_key, label in (
            ("feature_count", "Extracted Features"),
            ("sources_count", "Prior-Art Sources"),
            ("comparisons_count", "Comparisons"),
            ("gaps_count", "Technical Gaps"),
            ("recommendations_count", "Recommendations"),
        ):
            if field_key in snapshot:
                exec_kv.append(
                    ReportPreviewKeyValue(label=label, value=str(snapshot[field_key]))
                )

        for key, code, title in _CANONICAL_SECTION_ORDER:
            if key == "cover":
                sections.append(
                    ReportPreviewSection(
                        key=key,
                        code=code,
                        title=title,
                        available=True,
                        key_values=cover_kv,
                    )
                )
            elif key == "executive_summary":
                sections.append(
                    ReportPreviewSection(
                        key=key,
                        code=code,
                        title=title,
                        available=True,
                        paragraphs=[legacy_msg],
                        key_values=exec_kv,
                    )
                )
            elif key == "legal_disclaimer":
                disclaimer_text = _sanitize_text(
                    snapshot.get("legal_disclaimer") or REPORT_LEGAL_DISCLAIMER
                )
                sections.append(
                    ReportPreviewSection(
                        key=key,
                        code=code,
                        title=title,
                        available=True,
                        paragraphs=[disclaimer_text],
                    )
                )
            else:
                stage_flag = None
                if isinstance(av_raw, dict) and key in av_raw:
                    stage_flag = bool(av_raw.get(key))
                empty_note = (
                    "This stage was included in the generated PDF, but inline text is not stored in this legacy snapshot."
                    if stage_flag
                    else "Not performed or not stored in this report snapshot."
                )
                sections.append(
                    ReportPreviewSection(
                        key=key,
                        code=code,
                        title=title,
                        available=False,
                        empty_reason=empty_note,
                    )
                )
        return True, "legacy_summary", sections

    # Missing/empty snapshot -> return stored DB metadata + legal disclaimer without fabrication
    for key, code, title in _CANONICAL_SECTION_ORDER:
        if key == "cover":
            sections.append(
                ReportPreviewSection(
                    key=key,
                    code=code,
                    title=title,
                    available=True,
                    key_values=cover_kv,
                )
            )
        elif key == "legal_disclaimer":
            sections.append(
                ReportPreviewSection(
                    key=key,
                    code=code,
                    title=title,
                    available=True,
                    paragraphs=[REPORT_LEGAL_DISCLAIMER],
                )
            )
        else:
            sections.append(
                ReportPreviewSection(
                    key=key,
                    code=code,
                    title=title,
                    available=False,
                    empty_reason="Preview snapshot data is unavailable for this report.",
                )
            )
    return True, "metadata_only", sections


def _to_report_response(
    row: Report,
    duplicate_reused: bool = False,
    include_preview: bool = False,
) -> ReportMetadataResponse:
    snapshot = dict(row.report_snapshot or {}) if isinstance(row.report_snapshot, dict) else {}
    av_raw = snapshot.get("sections_available")
    availability = (
        ReportSectionAvailability.model_validate(av_raw)
        if isinstance(av_raw, dict)
        else None
    )
    inv_title = (
        row.invention.title
        if row.invention is not None
        else (_sanitize_text(snapshot.get("invention_title")) or None)
    )
    inv_status = row.invention.status if row.invention is not None else None

    preview_available = False
    preview_mode: PreviewMode | None = None
    preview_sections: list[ReportPreviewSection] = []
    if include_preview:
        preview_available, preview_mode, preview_sections = _build_preview_payload(row)

    return ReportMetadataResponse(
        report_id=row.report_id,
        invention_id=row.invention_id,
        invention_title=inv_title,
        invention_status=inv_status,
        analysis_id=row.analysis_id,
        search_run_id=row.search_run_id,
        report_title=row.report_title,
        file_name=row.file_name,
        file_size_bytes=row.file_size_bytes,
        mime_type=row.mime_type,
        generation_status=row.generation_status,  # type: ignore[arg-type]
        report_version=row.report_version,
        page_count=row.page_count,
        sha256_checksum=row.sha256_checksum,
        duplicate_reused=duplicate_reused,
        sections_available=availability,
        report_options=row.report_options,
        error_message=row.error_message,
        legal_disclaimer=REPORT_LEGAL_DISCLAIMER,
        preview_available=preview_available,
        preview_mode=preview_mode,
        preview_sections=preview_sections,
        generated_at=row.generated_at,
    )


def generate_invention_report(
    db: Session,
    invention_id: uuid.UUID,
    current_user: User,
    payload: GenerateReportRequest | None = None,
    settings: Settings | None = None,
    analysis_override: Any | None = None,
) -> ReportMetadataResponse:
    """Assemble saved M3-M6 data, render a ReportLab PDF, and store it privately."""
    cfg = settings or get_settings()
    req = payload or GenerateReportRequest()
    invention = get_owned_invention(db, invention_id, current_user)

    existing_reports = db.execute(
        select(Report)
        .where(Report.invention_id == invention.invention_id)
        .order_by(Report.report_version.desc(), Report.generated_at.desc())
    ).scalars().all()

    max_version = max((r.report_version for r in existing_reports), default=0)
    next_version = max_version + 1
    report_id = uuid.uuid4()

    owner = db.execute(
        select(User).where(User.user_id == invention.user_id)
    ).scalar_one_or_none() or current_user

    bundle = build_report_data_bundle(
        db=db,
        invention=invention,
        owner=owner,
        report_id=report_id,
        report_version=next_version,
        options=req,
        settings=cfg,
        analysis_override=analysis_override,
    )

    if not req.force_regenerate:
        matching = next(
            (
                r
                for r in existing_reports
                if r.generation_status == "completed" and r.input_signature == bundle.input_signature
            ),
            None,
        )
        if matching is not None:
            try:
                existing_path = resolve_private_report_path(
                    user_id=matching.user_id, file_key=matching.file_key, settings=cfg
                )
                if existing_path.exists() and existing_path.is_file():
                    return _to_report_response(matching, duplicate_reused=True)
            except AppException:
                pass

    file_key = f"{uuid.uuid4().hex}.pdf"
    download_filename = sanitize_download_filename(invention.title, version=next_version)
    stored_on_disk = False

    try:
        artifact = generate_report_pdf_bytes(bundle)
        _, sha256_hex = write_pdf_bytes_atomically(
            user_id=invention.user_id,
            file_key=file_key,
            pdf_bytes=artifact.pdf_bytes,
            settings=cfg,
        )
        stored_on_disk = True

        report_row = Report(
            report_id=report_id,
            user_id=invention.user_id,
            invention_id=invention.invention_id,
            analysis_id=bundle.analysis.analysis_id if bundle.analysis else None,
            search_run_id=bundle.search_run.search_run_id if bundle.search_run else None,
            report_title=bundle.report_title,
            file_name=download_filename,
            file_key=file_key,
            file_size_bytes=artifact.file_size_bytes,
            mime_type="application/pdf",
            generation_status="completed",
            report_version=next_version,
            report_options=req.model_dump(mode="json"),
            input_signature=bundle.input_signature,
            sha256_checksum=sha256_hex,
            page_count=artifact.page_count,
            report_snapshot=bundle.snapshot_dict,
            generated_at=bundle.generated_at,
        )
        db.add(report_row)
        db.add(
            SystemLog(
                user_id=current_user.user_id,
                level="INFO",
                module="report",
                message=(
                    f"Generated PDF report version={next_version} pages={artifact.page_count} "
                    f"for invention={invention.invention_id}."
                ),
            )
        )
        db.commit()
        db.refresh(report_row)
        return _to_report_response(report_row, duplicate_reused=False)
    except AppException:
        if stored_on_disk:
            delete_stored_report_file(user_id=invention.user_id, file_key=file_key, settings=cfg)
        db.rollback()
        raise
    except Exception as exc:
        if stored_on_disk:
            delete_stored_report_file(user_id=invention.user_id, file_key=file_key, settings=cfg)
        else:
            delete_stored_report_file(user_id=invention.user_id, file_key=file_key, settings=cfg)
        db.rollback()
        logger.exception("PDF report generation failed for invention=%s", invention.invention_id)
        try:
            db.add(
                SystemLog(
                    user_id=current_user.user_id,
                    level="ERROR",
                    module="report",
                    message=f"PDF report generation failed for invention={invention.invention_id}: {type(exc).__name__}",
                )
            )
            db.commit()
        except Exception:
            db.rollback()
        raise AppException(
            code="REPORT_GENERATION_FAILED",
            message="Failed to generate PDF report cleanly. Any partial files were cleaned up; please retry.",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        ) from exc


def list_invention_reports(
    db: Session,
    invention_id: uuid.UUID,
    current_user: User,
) -> ReportListResponse:
    """List PDF reports generated for an invention (owner or admin only)."""
    invention = get_owned_invention(db, invention_id, current_user)
    rows = db.execute(
        select(Report)
        .options(selectinload(Report.invention))
        .where(Report.invention_id == invention.invention_id)
        .order_by(Report.generated_at.desc(), Report.report_version.desc())
    ).scalars().all()
    items = [_to_report_response(r) for r in rows]
    return ReportListResponse(
        invention_id=invention.invention_id,
        total=len(items),
        items=items,
    )


def list_user_reports(
    db: Session,
    current_user: User,
    *,
    invention_id: uuid.UUID | None = None,
    q: str | None = None,
    limit: int = 20,
    offset: int = 0,
    all_users: bool = False,
) -> GlobalReportListResponse:
    """List reports across inventions strictly scoped to current user (or admin if explicit)."""
    if all_users and current_user.role != "admin":
        raise AppException(
            code="FORBIDDEN",
            message="Only administrators may query reports across all accounts.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    if invention_id is not None:
        get_owned_invention(db, invention_id, current_user)

    stmt = (
        select(Report)
        .join(Invention, Report.invention_id == Invention.invention_id)
        .options(selectinload(Report.invention))
    )
    if not (all_users and current_user.role == "admin"):
        stmt = stmt.where(Report.user_id == current_user.user_id)
    if invention_id is not None:
        stmt = stmt.where(Report.invention_id == invention_id)

    all_rows = db.execute(
        stmt.order_by(Report.generated_at.desc(), Report.report_version.desc())
    ).scalars().all()

    cleaned_q = (q or "").strip().lower()
    if cleaned_q:
        all_rows = [
            r
            for r in all_rows
            if cleaned_q in (r.report_title or "").lower()
            or cleaned_q in ((r.invention.title if r.invention else "") or "").lower()
        ]

    total = len(all_rows)
    page_rows = all_rows[offset : offset + limit]
    return GlobalReportListResponse(
        total=total,
        limit=limit,
        offset=offset,
        items=[_to_report_response(r) for r in page_rows],
    )


def _get_owned_report(
    db: Session,
    report_id: uuid.UUID,
    current_user: User,
) -> Report:
    row = db.execute(
        select(Report)
        .options(selectinload(Report.invention))
        .where(Report.report_id == report_id)
    ).scalar_one_or_none()
    if row is None:
        raise AppException(
            code="REPORT_NOT_FOUND",
            message="Report not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    owner_id = row.invention.user_id if row.invention is not None else row.user_id
    _assert_access(owner_id, current_user)
    return row


def get_report_metadata(
    db: Session,
    report_id: uuid.UUID,
    current_user: User,
) -> ReportMetadataResponse:
    """Return report metadata and sanitized section preview after ownership/admin check."""
    row = _get_owned_report(db, report_id, current_user)
    return _to_report_response(row, include_preview=True)


def prepare_report_download(
    db: Session,
    report_id: uuid.UUID,
    current_user: User,
    settings: Settings | None = None,
) -> tuple[Path, str, str]:
    """Validate ownership and locate the private PDF file for safe streaming."""
    cfg = settings or get_settings()
    row = _get_owned_report(db, report_id, current_user)
    if row.generation_status != "completed":
        raise AppException(
            code="REPORT_NOT_READY",
            message="Report is not ready for download.",
            status_code=status.HTTP_409_CONFLICT,
        )
    path = resolve_private_report_path(
        user_id=row.user_id, file_key=row.file_key, settings=cfg
    )
    if not path.exists() or not path.is_file():
        raise AppException(
            code="REPORT_FILE_MISSING",
            message="Stored PDF report file could not be found on server.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return path, row.file_name, row.mime_type or "application/pdf"


def delete_report(
    db: Session,
    report_id: uuid.UUID,
    current_user: User,
    settings: Settings | None = None,
) -> ReportDeleteResponse:
    """Delete a persisted report record and remove its private PDF file from disk."""
    cfg = settings or get_settings()
    row = _get_owned_report(db, report_id, current_user)
    user_id = row.user_id
    file_key = row.file_key
    db.delete(row)
    db.add(
        SystemLog(
            user_id=current_user.user_id,
            level="INFO",
            module="report",
            message=f"Deleted PDF report report_id={report_id}.",
        )
    )
    db.commit()
    delete_stored_report_file(user_id=user_id, file_key=file_key, settings=cfg)
    return ReportDeleteResponse(report_id=report_id)
