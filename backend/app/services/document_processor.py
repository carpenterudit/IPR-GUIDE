"""Secure file validation, private storage, SHA-256 checksums, and PDF/DOCX/TXT text extraction."""

from __future__ import annotations

import hashlib
import io
import os
import re
import uuid
import zipfile
from dataclasses import dataclass
from pathlib import Path

import docx
import pymupdf  # PyMuPDF
from fastapi import status

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}
ALLOWED_MIME_BY_TYPE: dict[str, set[str]] = {
    "pdf": {"application/pdf", "application/x-pdf", "application/octet-stream"},
    "docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/zip",
        "application/octet-stream",
    },
    "txt": {"text/plain", "text/markdown", "application/octet-stream"},
}
CANONICAL_MIME_BY_TYPE: dict[str, str] = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "txt": "text/plain",
}
_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._ -]+")


@dataclass(frozen=True)
class ValidatedUpload:
    """Validated upload payload ready for private disk storage."""

    safe_filename: str
    file_type: str  # "pdf" | "docx" | "txt"
    mime_type: str
    file_size_bytes: int
    sha256_checksum: str
    storage_key: str
    content: bytes


@dataclass(frozen=True)
class ExtractionResult:
    """Outcome of text extraction on an uploaded document."""

    status: str  # "completed" | "failed"
    method: str | None
    page_count: int | None
    extracted_text: str | None
    error_message: str | None


def sanitize_filename(original_name: str | None) -> str:
    """Strip directory components and unsafe characters to prevent path traversal."""
    base = os.path.basename((original_name or "").replace("\\", "/")).strip()
    base = re.sub(r"\.{2,}", ".", base)
    cleaned = _SAFE_FILENAME_RE.sub("_", base).strip(" ._")
    if not cleaned:
        return "document.txt"
    return cleaned[:255]


def _detect_and_verify_file_type(
    safe_name: str,
    declared_mime: str | None,
    content: bytes,
) -> tuple[str, str]:
    """Verify extension, declared MIME (if provided), and actual binary magic bytes."""
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise AppException(
            code="UNSUPPORTED_FILE_TYPE",
            message="Only PDF, DOCX, and TXT files are supported.",
            status_code=status.HTTP_400_BAD_REQUEST,
            details={"allowed_extensions": sorted(ALLOWED_EXTENSIONS)},
        )

    file_type = ext.lstrip(".")
    normalized_mime = (declared_mime or "").split(";")[0].strip().lower()
    if normalized_mime and normalized_mime not in ALLOWED_MIME_BY_TYPE[file_type]:
        raise AppException(
            code="UNSUPPORTED_FILE_TYPE",
            message=f"Declared content type '{normalized_mime}' is invalid for .{file_type} files.",
            status_code=status.HTTP_400_BAD_REQUEST,
            details={"allowed_extensions": sorted(ALLOWED_EXTENSIONS)},
        )

    # Magic-byte verification (never trust extension or MIME alone)
    if file_type == "pdf":
        if not content.lstrip()[:5].startswith(b"%PDF-"):
            raise AppException(
                code="UNSUPPORTED_FILE_TYPE",
                message="File content does not match a valid PDF header.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
    elif file_type == "docx":
        if not content.startswith((b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")):
            raise AppException(
                code="UNSUPPORTED_FILE_TYPE",
                message="File content does not match a valid DOCX archive.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
    elif file_type == "txt":
        if b"\x00" in content or content.startswith(
            (b"%PDF-", b"MZ", b"\x7fELF", b"\x89PNG", b"\xff\xd8\xff", b"PK\x03\x04")
        ):
            raise AppException(
                code="UNSUPPORTED_FILE_TYPE",
                message="Plain text upload appears to contain binary or executable content.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

    return file_type, CANONICAL_MIME_BY_TYPE[file_type]


def validate_upload_bytes(
    original_filename: str | None,
    declared_mime: str | None,
    content: bytes,
    settings: Settings | None = None,
) -> ValidatedUpload:
    """Validate uploaded file bytes, size, magic bytes, and compute SHA-256 checksum."""
    cfg = settings or get_settings()
    safe_name = sanitize_filename(original_filename)
    size_bytes = len(content)

    if size_bytes == 0:
        raise AppException(
            code="EMPTY_FILE",
            message="Uploaded file is empty.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if size_bytes > cfg.max_upload_bytes:
        raise AppException(
            code="FILE_TOO_LARGE",
            message=f"File size exceeds the maximum limit of {cfg.max_upload_mb} MB.",
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            details={"max_size_mb": cfg.max_upload_mb, "file_size_bytes": size_bytes},
        )

    file_type, canonical_mime = _detect_and_verify_file_type(
        safe_name=safe_name,
        declared_mime=declared_mime,
        content=content,
    )

    checksum = hashlib.sha256(content).hexdigest()
    storage_key = f"{uuid.uuid4().hex}.{file_type}"

    return ValidatedUpload(
        safe_filename=safe_name,
        file_type=file_type,
        mime_type=canonical_mime,
        file_size_bytes=size_bytes,
        sha256_checksum=checksum,
        storage_key=storage_key,
        content=content,
    )


def resolve_private_upload_path(
    user_id: uuid.UUID,
    storage_key: str,
    settings: Settings | None = None,
) -> Path:
    """Resolve and verify storage path strictly inside private UPLOAD_DIR (anti-traversal)."""
    cfg = settings or get_settings()
    base_dir = Path(cfg.upload_dir).resolve()
    clean_key = os.path.basename(storage_key)
    if clean_key != storage_key or ".." in clean_key:
        raise AppException(
            code="INVALID_STORAGE_KEY",
            message="Invalid storage key.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    user_dir = (base_dir / str(user_id)).resolve()
    target_path = (user_dir / clean_key).resolve()
    if not target_path.is_relative_to(base_dir):
        raise AppException(
            code="INVALID_STORAGE_PATH",
            message="Invalid file storage path.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    return target_path


def save_upload_to_private_storage(
    user_id: uuid.UUID,
    validated: ValidatedUpload,
    settings: Settings | None = None,
) -> Path:
    """Persist validated file outside web-accessible directories."""
    target_path = resolve_private_upload_path(
        user_id=user_id,
        storage_key=validated.storage_key,
        settings=settings,
    )
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_bytes(validated.content)
    return target_path


def delete_stored_file(
    user_id: uuid.UUID,
    storage_key: str,
    settings: Settings | None = None,
) -> None:
    """Safely delete a stored upload file if it exists."""
    try:
        target_path = resolve_private_upload_path(
            user_id=user_id,
            storage_key=storage_key,
            settings=settings,
        )
        if target_path.exists() and target_path.is_file():
            target_path.unlink()
    except OSError:
        pass


def _normalize_extracted_text(raw_text: str) -> str:
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in raw_text.splitlines()]
    collapsed = "\n".join(line for line in lines if line)
    return re.sub(r"\n{3,}", "\n\n", collapsed).strip()


def extract_text_from_bytes(file_type: str, content: bytes) -> ExtractionResult:
    """Extract normalized plain text from PDF, DOCX, or TXT bytes safely."""
    try:
        if file_type == "pdf":
            return _extract_pdf(content)
        if file_type == "docx":
            return _extract_docx(content)
        if file_type == "txt":
            return _extract_txt(content)
    except Exception:
        return ExtractionResult(
            status="failed",
            method=None,
            page_count=None,
            extracted_text=None,
            error_message="Document text extraction failed due to an unreadable or corrupted file.",
        )

    return ExtractionResult(
        status="failed",
        method=None,
        page_count=None,
        extracted_text=None,
        error_message=f"Unsupported file type '{file_type}'.",
    )


def _extract_pdf(content: bytes) -> ExtractionResult:
    try:
        with pymupdf.open(stream=content, filetype="pdf") as pdf_doc:
            if pdf_doc.is_encrypted:
                return ExtractionResult(
                    status="failed",
                    method="pdf_text",
                    page_count=pdf_doc.page_count,
                    extracted_text=None,
                    error_message="PDF is password-protected or encrypted. Please upload an unlocked PDF.",
                )
            page_count = pdf_doc.page_count
            pages_text = [page.get_text("text") for page in pdf_doc]
    except Exception:
        return ExtractionResult(
            status="failed",
            method="pdf_text",
            page_count=None,
            extracted_text=None,
            error_message="Failed to parse PDF document. The file may be corrupted or truncated.",
        )

    normalized = _normalize_extracted_text("\n\n".join(pages_text))
    if len(normalized) < 10:
        return ExtractionResult(
            status="failed",
            method="pdf_text",
            page_count=page_count,
            extracted_text=None,
            error_message=(
                "No selectable text could be extracted from this PDF. "
                "If it is a scanned image PDF, please upload a text-based PDF, DOCX, TXT, or enter the description manually."
            ),
        )

    return ExtractionResult(
        status="completed",
        method="pdf_text",
        page_count=page_count,
        extracted_text=normalized,
        error_message=None,
    )


def _extract_docx(content: bytes) -> ExtractionResult:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            if "word/document.xml" not in zf.namelist():
                return ExtractionResult(
                    status="failed",
                    method="docx",
                    page_count=None,
                    extracted_text=None,
                    error_message="Corrupted DOCX archive: missing word/document.xml.",
                )
        doc = docx.Document(io.BytesIO(content))
        parts: list[str] = [p.text for p in doc.paragraphs if p.text and p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(
                    cell.text.strip() for cell in row.cells if cell.text and cell.text.strip()
                )
                if row_text:
                    parts.append(row_text)
    except Exception:
        return ExtractionResult(
            status="failed",
            method="docx",
            page_count=None,
            extracted_text=None,
            error_message="Failed to parse DOCX document. The file may be corrupted.",
        )

    normalized = _normalize_extracted_text("\n".join(parts))
    if len(normalized) < 10:
        return ExtractionResult(
            status="failed",
            method="docx",
            page_count=None,
            extracted_text=None,
            error_message="DOCX document contains insufficient readable text.",
        )

    return ExtractionResult(
        status="completed",
        method="docx",
        page_count=None,
        extracted_text=normalized,
        error_message=None,
    )


def _extract_txt(content: bytes) -> ExtractionResult:
    decoded: str | None = None
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            decoded = content.decode(encoding)
            break
        except UnicodeDecodeError:
            continue

    if decoded is None:
        return ExtractionResult(
            status="failed",
            method="txt",
            page_count=None,
            extracted_text=None,
            error_message="Could not decode text file using UTF-8 or Latin-1.",
        )

    normalized = _normalize_extracted_text(decoded)
    if len(normalized) < 10:
        return ExtractionResult(
            status="failed",
            method="txt",
            page_count=None,
            extracted_text=None,
            error_message="Text document contains insufficient readable text.",
        )

    return ExtractionResult(
        status="completed",
        method="txt",
        page_count=None,
        extracted_text=normalized,
        error_message=None,
    )
