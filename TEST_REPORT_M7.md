# IPR Guide — M7 Test Report

**Backend Test Command:** `.\.venv\Scripts\python.exe -m pytest -v -rs` (inside `F:\Udit Minor 1\IPR-Guide\backend`)  
**Alembic Verification:** `.\.venv\Scripts\python.exe -m alembic history` & `alembic upgrade head --sql`  
**Frontend Build / Typecheck Command:** `npm.cmd run build` (`tsc -b && vite build` inside `F:\Udit Minor 1\IPR-Guide\frontend`)  
**Execution Date:** 2026-11-25

---

## 1. Exact Summary Counts

### Backend (`pytest -v -rs`, Duration: `105.69s`)
| Category | Count | Details |
|---|---|---|
| **Total Collected** | **80** | Full M1 + M2 + M3 + M4 + M5 + M6 + M7 backend suite |
| **Passed** | **71** | All 66 M1–M6 unit/API tests + 5 new M7 PDF, storage-security, and API tests |
| **Failed** | **0** | Initial M7 defects caught & fixed (`..` sequence survival in `sanitize_download_filename`, double-escaped `&amp;` strings passed into `_section_divider`/`_callout_box`) and re-verified |
| **Skipped / Blocked / Not Executed** | **9** | Live PostgreSQL 16 (8 tests: migration check + auth/rate-limit/M3/M4/M5/M6/M7 persistence) and live Redis 7 (1 test) unavailable on host (`5432`/`6379` closed); SQLite was **not** substituted |

### Mocked External APIs vs Live Integration Disclosure
- **Mocked HTTP Tests:** M4 Gemini feature extraction, M5 OpenAlex/Crossref/arXiv adapters, and M6 Gemini embeddings/semantic comparison were verified via `httpx.MockTransport` mocks (zero live external API calls required).
- **Local Deterministic PDF Generation (No External API Needed):** M7 PDF generation (`ReportLab 4.5.1`) runs locally and was verified against `PyMuPDF` (`pymupdf`) text/page extraction.

### Alembic Migration Verification
- `alembic history` confirmed linear chain `<base> -> 0001_initial_schema -> 0002_m3_inventions_documents -> 0003_m4_feature_extraction -> 0004_m5_prior_art_discovery -> 0005_m6_comparison_gaps -> 0006_m7_reports (head)`.
- `alembic upgrade head --sql` exited `0` (`ALEMBIC_SQL_OK`), generating valid `PostgresqlImpl` DDL extending `reports` cleanly. Live execution (`alembic upgrade head`) remains **BLOCKED** until PostgreSQL 16 is running.

### Frontend (`tsc -b && vite build`, Duration: `3m 37s`)
- **Status:** **PASSED (`exit code 0`, `0` TypeScript or Vite bundling errors)** — `1704` modules transformed (`dist/index.html` `0.48 kB`, `dist/assets/index-IQxhgqwk.css` `20.28 kB`, `dist/assets/index-D3GrFxuN.js` `376.99 kB`).
- **Frontend UI Test Limitation:** `vitest` is not installed in `frontend/package.json`; UI loading, success, error+retry, confirmation, and unavailable-stage states were validated by TypeScript compilation (`tsc -b`) and Vite production bundling (`vite build`), while runtime React Testing Library specs were not executed.

### Representative PDF Inspection Result
- **Artifact Generated:** `sample_m7_report.pdf` (generated from deterministic full M3–M6 fixture with 6 prior-art sources)
- **Measured Output (`pymupdf` inspection):**
  - `PAGES: 5` A4 pages (`Page 1 of 5` .. `Page 5 of 5`)
  - `BYTES: 60139`
  - `AMP_LITERAL_COUNT: 0` (clean XML entity escaping confirmed)
  - `DISCLAIMER_OK: True` (verified presence of Cover Page, TOC, Sections B–K, `"Model / Algorithmic Similarity Estimate — Not a Legal Determination"`, `"does NOT"` legal prohibitions list, Unicode `25°C`, safe `<link>` URL wrapping, and running header/footer).

---

## 2. Newly Added M7 Tests Passing (5)

- **`tests/test_pdf_generator.py` (3 passed):**
  - `test_full_pdf_contains_all_sections_disclaimers_unicode_and_page_numbers` — Asserts `%PDF-` header, multi-page A4 output, Cover + Contents + Sections B–K headings, `Page 1 of N`..`Page N of N`, Unicode `25°C`, and mandatory non-legal & similarity disclaimers via `PyMuPDF` extraction
  - `test_pdf_handles_missing_stages_and_empty_description_without_fabrication` — Verifies missing M4 analysis, M5 discovery, M6 comparison, gaps, and recommendations explicitly render `"Not Performed"` / `"Not Available"` notices without fabricating sections
  - `test_pdf_handles_long_descriptions_large_sources_and_long_unsafe_urls` — Tests `15,000+` char invention description + `24` sources spanning 4+ pages, ultra-long URL wrapping, and `javascript:alert(1)` link rejection
- **`tests/test_report_storage_and_api.py` (2 passed):**
  - `test_storage_path_traversal_and_uuid_filename_security` — Verifies `sanitize_download_filename` strips `..` and slashes, UUID `.pdf` keys isolate under `REPORT_DIR/{user_id}/`, and traversal keys (`../escape.pdf`, `..\escape.pdf`, `nested/file.pdf`, `.txt`) raise HTTP `400`
  - `test_m7_report_api_lifecycle_ownership_duplicate_and_failure_cleanup` — Verifies `401` unauthenticated across all 5 endpoints, `403` cross-user isolation, `200` owner/admin metadata access without leaking filesystem paths, `duplicate_reused=True` reuse vs `force_regenerate=True` v2 versioning, `X-Content-Type-Options: nosniff` + `Cache-Control: private, no-store` PDF download, `404` missing report/missing disk file, `200` delete removing DB record & disk file, and `500` generation failure leaving zero `.tmp` or orphaned `.pdf` files

*(Also updated `tests/test_models.py` to assert `reports` foreign keys `{"users", "inventions", "analyses", "invention_search_runs"}`; both model tests pass.)*

---

## 3. Blocked / Not Executed Live Integration Tests (9)

1. `tests/test_database_migrations.py::test_postgres_connectivity_and_schema_if_available` — **BLOCKED** (PostgreSQL unreachable on `127.0.0.1:5432`)
2. `tests/test_postgres_redis_integration.py::test_postgres_auth_persistence_rotation_and_reuse_integration` — **BLOCKED** (Live PostgreSQL 16 unavailable)
3. `tests/test_postgres_redis_integration.py::test_postgres_sliding_window_fallback_integration` — **BLOCKED** (Live PostgreSQL 16 unavailable)
4. `tests/test_postgres_redis_integration.py::test_redis_sliding_window_live_integration` — **BLOCKED** (Live Redis 7 unavailable)
5. `tests/test_postgres_redis_integration.py::test_postgres_m3_invention_and_document_persistence_integration` — **BLOCKED** (Live PostgreSQL 16 unavailable)
6. `tests/test_postgres_redis_integration.py::test_postgres_m4_analysis_and_features_persistence_integration` — **BLOCKED** (Live PostgreSQL 16 unavailable)
7. `tests/test_postgres_redis_integration.py::test_postgres_m5_discovery_persistence_integration` — **BLOCKED** (Live PostgreSQL 16 unavailable)
8. `tests/test_postgres_redis_integration.py::test_postgres_m6_comparison_and_gaps_persistence_integration` — **BLOCKED** (Live PostgreSQL 16 unavailable)
9. `tests/test_postgres_redis_integration.py::test_postgres_m7_report_persistence_and_download_integration` — **BLOCKED** (Live PostgreSQL 16 unavailable)

---

## 4. Commands to Execute Pending Live Integration Tests

```powershell
cd "F:\Udit Minor 1\IPR-Guide"
docker compose up -d

cd "F:\Udit Minor 1\IPR-Guide\backend"
.\.venv\Scripts\Activate.ps1
alembic upgrade head
pytest -v tests/test_database_migrations.py tests/test_postgres_redis_integration.py -rs
```
