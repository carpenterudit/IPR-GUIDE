# IPR Guide — M3 Test Report

**Backend Test Command:** `.\.venv\Scripts\python.exe -m pytest -v -rs` (inside `F:\Udit Minor 1\IPR-Guide\backend`)  
**Frontend Build / Typecheck Command:** `npm.cmd run build` (`tsc -b && vite build` inside `F:\Udit Minor 1\IPR-Guide\frontend`)  
**Execution Date:** 2026-11-25

---

## 1. Exact Summary Counts

### Backend (`pytest -v -rs`, Duration: `59.28s`)
| Category | Count | Details |
|---|---|---|
| **Total Collected** | **44** | Full M1 + M2 + M3 backend suite |
| **Passed** | **39** | All M1, M2, and M3 unit, validation, extraction, CRUD, ownership, and upload API tests |
| **Failed** | **0** | Initial failure in `test_filename_sanitization_and_path_traversal_guard` (`evil..pdf` -> `evilpdf`) was fixed by collapsing `\.{2,}` to `.` and re-verified |
| **Skipped (Blocked / Not Executed)** | **5** | Live PostgreSQL 16 (4 tests) and live Redis 7 (1 test) unavailable on host (`5432`/`6379` closed); SQLite was **not** substituted |

### Frontend (`tsc -b && vite build`, Duration: `2m 28s`)
- **Status:** **PASSED (`0` TypeScript or Vite bundling errors)** — produced `dist/index.html`, `dist/assets/index-C1nSkqEd.css`, and `dist/assets/index-DvPonmNt.js` (`1696` modules transformed).

---

## 2. Newly Added M3 Tests Passing (8)

- **`tests/test_document_processor.py` (4 passed):**
  - `test_invention_schema_validation_and_limits` — Pydantic v2 title/content validation and deduplication of `keywords` & `key_features`
  - `test_filename_sanitization_and_path_traversal_guard` — Path-traversal stripping (`../../etc/passwd.txt`, `evil..pdf`) and `resolve_private_upload_path` containment checks
  - `test_validate_upload_rejects_empty_oversized_and_spoofed_files` — `400` empty/disguised `.exe`-as-`.pdf`, `413` oversized (`> max_upload_mb`), SHA-256 checksum & UUID storage key
  - `test_extract_text_pdf_docx_txt_and_corrupted_handling` — Real `PyMuPDF` PDF, `python-docx` DOCX, UTF-8 TXT extraction; graceful `failed` handling on corrupted PDF, blank/scanned PDF, and corrupted DOCX
- **`tests/test_inventions_api.py` (4 passed):**
  - `test_inventions_require_authentication` — `401` on unauthenticated invention requests
  - `test_invention_crud_draft_submitted_archive_and_ownership` — Draft/submitted CRUD, `403` for non-owner, `200` for `admin`, `?archive=true`, and permanent delete (`404`)
  - `test_document_upload_pdf_docx_txt_errors_and_cleanup` — Live upload/extraction of PDF, DOCX, TXT (`201`), `403` document isolation, `400` spoofed binary, `413` oversized, `422 TEXT_EXTRACTION_FAILED` corrupted PDF, zero server path leakage, and disk cleanup on document/invention deletion
  - `test_db_failure_cleans_up_stored_upload_file` — Confirms stored upload file is removed from disk if PostgreSQL commit fails (`503`)

*(All 31 M1 + M2 unit/API tests also continued to pass after M3 changes.)*

---

## 3. Blocked / Not Executed Live Integration Tests (5)

1. `tests/test_database_migrations.py::test_postgres_connectivity_and_schema_if_available` — **BLOCKED** (PostgreSQL unreachable on `127.0.0.1:5432`)
2. `tests/test_postgres_redis_integration.py::test_postgres_auth_persistence_rotation_and_reuse_integration` — **BLOCKED** (Live PostgreSQL 16 unavailable)
3. `tests/test_postgres_redis_integration.py::test_postgres_sliding_window_fallback_integration` — **BLOCKED** (Live PostgreSQL 16 unavailable)
4. `tests/test_postgres_redis_integration.py::test_redis_sliding_window_live_integration` — **BLOCKED** (Live Redis 7 unavailable)
5. `tests/test_postgres_redis_integration.py::test_postgres_m3_invention_and_document_persistence_integration` — **BLOCKED** (Live PostgreSQL 16 unavailable)

---

## 4. Commands to Execute Pending Integration Tests

```powershell
cd "F:\Udit Minor 1\IPR-Guide"
docker compose up -d

cd "F:\Udit Minor 1\IPR-Guide\backend"
.\.venv\Scripts\Activate.ps1
alembic upgrade head
pytest -v tests/test_database_migrations.py tests/test_postgres_redis_integration.py -rs
```
