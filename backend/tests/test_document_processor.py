"""Unit tests for M3 schemas, file validation, anti-traversal, SHA-256, and PDF/DOCX/TXT extraction."""

from __future__ import annotations

import hashlib
import io
import uuid
from pathlib import Path

import docx
import fitz
import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.core.exceptions import AppException
from app.schemas.invention import InventionCreateRequest
from app.services.document_processor import (
    extract_text_from_bytes,
    resolve_private_upload_path,
    sanitize_filename,
    validate_upload_bytes,
)


def _make_sample_pdf(text: str = "Automated solar soil telemetry probe using dual capacitive electrodes.") -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def _make_sample_docx(text: str = "Adaptive LoRaWAN gateway controller with dynamic duty cycling.") -> bytes:
    d = docx.Document()
    d.add_paragraph(text)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def test_invention_schema_validation_and_limits() -> None:
    with pytest.raises(ValidationError):
        InventionCreateRequest(title="ab", status="draft")

    with pytest.raises(ValidationError, match="20 characters"):
        InventionCreateRequest(
            title="Valid Invention Title",
            description="Too short",
            status="submitted",
        )

    valid = InventionCreateRequest(
        title="  Smart Grid Inverter  ",
        problem_statement="High harmonic distortion in rural microgrid inverters.",
        keywords=["inverter", "Microgrid", "inverter"],
        key_features=["Active harmonic filter", "active harmonic filter", "MPPT stage"],
        status="submitted",
    )
    assert valid.title == "Smart Grid Inverter"
    assert valid.keywords == ["inverter", "Microgrid"]
    assert valid.key_features == ["Active harmonic filter", "MPPT stage"]


def test_filename_sanitization_and_path_traversal_guard(tmp_path: Path) -> None:
    assert sanitize_filename("../../etc/passwd.txt") == "passwd.txt"
    assert sanitize_filename(r"C:\Windows\System32\evil..pdf") == "evil.pdf"

    cfg = Settings(upload_dir=str(tmp_path))
    uid = uuid.uuid4()
    safe_path = resolve_private_upload_path(uid, "abc123.pdf", settings=cfg)
    assert safe_path.is_relative_to(tmp_path.resolve())

    with pytest.raises(AppException) as exc:
        resolve_private_upload_path(uid, "../escape.pdf", settings=cfg)
    assert exc.value.status_code == 400


def test_validate_upload_rejects_empty_oversized_and_spoofed_files(tmp_path: Path) -> None:
    cfg = Settings(upload_dir=str(tmp_path), max_upload_mb=1)

    with pytest.raises(AppException) as exc_empty:
        validate_upload_bytes("notes.txt", "text/plain", b"", settings=cfg)
    assert exc_empty.value.status_code == 400

    with pytest.raises(AppException) as exc_big:
        validate_upload_bytes("huge.txt", "text/plain", b"A" * (1024 * 1024 + 5), settings=cfg)
    assert exc_big.value.status_code == 413

    with pytest.raises(AppException) as exc_ext:
        validate_upload_bytes("payload.exe", "application/octet-stream", b"MZ\x90\x00", settings=cfg)
    assert exc_ext.value.status_code == 400

    # Spoofed EXE renamed to .pdf
    with pytest.raises(AppException) as exc_spoof:
        validate_upload_bytes("fake.pdf", "application/pdf", b"MZ\x90\x00notapdf", settings=cfg)
    assert exc_spoof.value.status_code == 400

    # Valid PDF computes SHA-256 and UUID key
    pdf_bytes = _make_sample_pdf()
    validated = validate_upload_bytes("spec.pdf", "application/pdf", pdf_bytes, settings=cfg)
    assert validated.file_type == "pdf"
    assert validated.sha256_checksum == hashlib.sha256(pdf_bytes).hexdigest()
    assert validated.storage_key.endswith(".pdf")


def test_extract_text_pdf_docx_txt_and_corrupted_handling() -> None:
    pdf_res = extract_text_from_bytes("pdf", _make_sample_pdf())
    assert pdf_res.status == "completed"
    assert pdf_res.page_count == 1
    assert "capacitive electrodes" in (pdf_res.extracted_text or "")

    docx_res = extract_text_from_bytes("docx", _make_sample_docx())
    assert docx_res.status == "completed"
    assert "LoRaWAN gateway" in (docx_res.extracted_text or "")

    txt_res = extract_text_from_bytes("txt", b"Low-cost enzymatic biosensor strip for glucose testing.")
    assert txt_res.status == "completed"
    assert "enzymatic biosensor" in (txt_res.extracted_text or "")

    # Corrupted PDF
    corrupt_pdf = extract_text_from_bytes("pdf", b"%PDF-1.7\n%%corrupted-binary-stream")
    assert corrupt_pdf.status == "failed"
    assert corrupt_pdf.error_message

    # Blank / scanned PDF with no selectable text
    blank_doc = fitz.open()
    blank_doc.new_page()
    blank_pdf_bytes = blank_doc.tobytes()
    blank_doc.close()
    blank_res = extract_text_from_bytes("pdf", blank_pdf_bytes)
    assert blank_res.status == "failed"
    assert "No selectable text" in (blank_res.error_message or "")

    # Corrupted DOCX
    corrupt_docx = extract_text_from_bytes("docx", b"PK\x03\x04not-a-valid-zip")
    assert corrupt_docx.status == "failed"
    assert corrupt_docx.error_message
