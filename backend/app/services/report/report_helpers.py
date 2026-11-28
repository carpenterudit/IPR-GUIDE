"""Security, text escaping, URL wrapping, and private file storage helpers for PDF reports (M7)."""

from __future__ import annotations

import hashlib
import os
import re
import uuid
from pathlib import Path
from urllib.parse import urlparse
from xml.sax.saxutils import escape

from fastapi import status

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException

_SAFE_DOWNLOAD_RE = re.compile(r"[^A-Za-z0-9._ -]+")


def escape_pdf_text(value: object | None, default: str = "Not available") -> str:
    """Safely escape user or external text for ReportLab Paragraph XML and strip control bytes."""
    if value is None:
        return default
    raw = str(value)
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", raw).strip()
    if not cleaned:
        return default
    return escape(cleaned, {'"': "&quot;", "'": "&#x27;"})


def sanitize_download_filename(title: str, version: int = 1) -> str:
    """Build a safe human-friendly PDF filename free of dot-dot traversal sequences."""
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", (title or "invention").strip())
    cleaned = re.sub(r"_+", "_", cleaned).strip(" _-")[:80]
    if not cleaned:
        cleaned = "invention"
    return f"IPR_Report_{cleaned}_v{version}.pdf"


def sanitize_safe_http_url(url: str | None) -> str | None:
    """Allow only valid http(s) URLs before embedding links in PDFs."""
    if not url:
        return None
    stripped = url.strip()
    try:
        parsed = urlparse(stripped)
    except ValueError:
        return None
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        return None
    return stripped


def wrap_long_url_html(url: str | None, max_display_len: int = 240) -> str:
    """Format a validated http(s) URL into safe ReportLab Paragraph markup with break opportunities."""
    safe_url = sanitize_safe_http_url(url)
    if not safe_url:
        return "Not available"
    display = safe_url[:max_display_len] + ("..." if len(safe_url) > max_display_len else "")
    # Insert zero-width spaces after slash, dot, hyphen, query separators so narrow table cells wrap cleanly
    wrappable = (
        escape(display, {'"': "&quot;", "'": "&#x27;"})
        .replace("/", "/&#8203;")
        .replace("?", "?&#8203;")
        .replace("&amp;", "&amp;&#8203;")
        .replace("-", "-&#8203;")
    )
    href = escape(safe_url, {'"': "&quot;", "'": "&#x27;"})
    return f'<link href="{href}" color="#2563EB"><u>{wrappable}</u></link>'


def truncate_for_pdf(text: str | None, max_chars: int = 12000, default: str = "Not provided") -> str:
    """Normalize and bound ultra-long text cleanly while preserving readability."""
    if not text:
        return default
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text).strip()
    if not cleaned:
        return default
    if len(cleaned) > max_chars:
        return cleaned[:max_chars].rstrip() + " [... truncated for PDF length ...]"
    return cleaned


def resolve_private_report_path(
    user_id: uuid.UUID,
    file_key: str,
    settings: Settings | None = None,
) -> Path:
    """Resolve and validate PDF storage path strictly inside private REPORT_DIR (anti-traversal)."""
    cfg = settings or get_settings()
    base_dir = Path(cfg.report_dir).resolve()
    clean_key = os.path.basename(file_key)
    if clean_key != file_key or ".." in clean_key or not clean_key.endswith(".pdf"):
        raise AppException(
            code="INVALID_REPORT_STORAGE_KEY",
            message="Invalid report storage key.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    user_dir = (base_dir / str(user_id)).resolve()
    target_path = (user_dir / clean_key).resolve()
    if not target_path.is_relative_to(base_dir):
        raise AppException(
            code="INVALID_REPORT_STORAGE_PATH",
            message="Invalid report storage path.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    return target_path


def write_pdf_bytes_atomically(
    user_id: uuid.UUID,
    file_key: str,
    pdf_bytes: bytes,
    settings: Settings | None = None,
) -> tuple[Path, str]:
    """Persist PDF bytes via temporary file in private storage and return (path, sha256)."""
    target_path = resolve_private_report_path(user_id=user_id, file_key=file_key, settings=settings)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target_path.with_suffix(".pdf.tmp")
    try:
        tmp_path.write_bytes(pdf_bytes)
        os.replace(tmp_path, target_path)
    except Exception:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        raise
    sha256 = hashlib.sha256(pdf_bytes).hexdigest()
    return target_path, sha256


def delete_stored_report_file(
    user_id: uuid.UUID,
    file_key: str,
    settings: Settings | None = None,
) -> None:
    """Delete stored PDF (and any leftover .tmp) safely if present."""
    try:
        target_path = resolve_private_report_path(
            user_id=user_id, file_key=file_key, settings=settings
        )
        for candidate in (target_path, target_path.with_suffix(".pdf.tmp")):
            if candidate.exists() and candidate.is_file():
                candidate.unlink()
    except (AppException, OSError):
        pass
