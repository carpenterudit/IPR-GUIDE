# IPR Guide — M4 Test Report

**Backend Test Command:** `.\.venv\Scripts\python.exe -m pytest -v -rs` (inside `F:\Udit Minor 1\IPR-Guide\backend`)  
**Alembic Verification:** `.\.venv\Scripts\python.exe -m alembic history` & `alembic upgrade head --sql`  
**Frontend Build / Typecheck Command:** `npm.cmd run build` (`tsc -b && vite build` inside `F:\Udit Minor 1\IPR-Guide\frontend`)  
**Execution Date:** 2026-11-25

---

## 1. Exact Summary Counts

### Backend (`pytest -v -rs`, Duration: `78.06s`)
| Category | Count | Details |
|---|---|---|
| **Total Collected** | **55** | Full M1 + M2 + M3 + M4 backend suite |
| **Passed** | **49** | All M1, M2, M3, and 10 M4 unit/mocked/API tests |
| **Failed** | **0** | Zero failures (no assertions weakened or removed) |
| **Blocked / Skipped / Not Executed** | **6** | Live PostgreSQL 16 (5 tests) and live Redis 7 (1 test) unavailable on host (`5432`/`6379` closed); SQLite was **not** substituted |

### Gemini Testing Scope (Honesty Notice)
- **Mocked HTTP Only:** Gemini provider behavior (`test_gemini_provider_with_mocked_http_success_and_key_in_header`, `test_gemini_retries_on_timeout_and_rejects_malformed_json`) was verified using **`httpx.MockTransport` mocked HTTP responses**, **NOT** a live `GEMINI_API_KEY` (`GEMINI_API_KEY` is blank in `.env`).

### Alembic Migration Verification
- `alembic history` confirmed clean linear chain `<base> -> 0001_initial_schema -> 0002_m3_inventions_documents -> 0003_m4_feature_extraction (head)`.
- `alembic upgrade head --sql` generated valid PostgreSQL DDL (`PostgresqlImpl`) for all 16 tables + M3 + M4 columns and constraints. Live execution (`alembic upgrade head`) remains **BLOCKED** until PostgreSQL 16 is running.

### Frontend (`tsc -b && vite build`, Duration: `6.44s`)
- **Status:** **PASSED (`0` TypeScript or Vite bundling errors)** — `1698` modules transformed (`dist/index.html`, CSS, and JS bundles generated).

---

## 2. Newly Added M4 Tests Passing (10)

- **`tests/test_ai_providers.py` (6 passed):**
  - `test_schema_sanitizes_html_and_grounding_rejects_fabricated_evidence` — Strips `<script>` tags, deduplicates features, and clears ungrounded fabricated `evidence_text`
  - `test_prompt_injection_delimiters_escaped` — Verifies `<UNTRUSTED_INVENTION_INPUT>` isolation and closing-tag escaping
  - `test_deterministic_mock_provider_marks_fallback_explicitly` — Verifies `extraction_method == "deterministic"`, `is_fallback == True`, and explicit warning
  - `test_gemini_provider_with_mocked_http_success_and_key_in_header` — Mocked Gemini HTTP `200` response verifying `x-goog-api-key` header (not URL) and `extraction_method == "ai"`
  - `test_gemini_retries_on_timeout_and_rejects_malformed_json` — Verifies timeout + `503` retry count (`3` attempts) and `AIProviderError` on malformed JSON
  - `test_factory_falls_back_explicitly_when_gemini_key_missing` — Verifies graceful fallback when `GEMINI_API_KEY` is blank with explicit warning
- **`tests/test_analyses_api.py` (4 passed):**
  - `test_analysis_endpoints_require_auth_and_enforce_ownership` — `401` unauthenticated, `403` non-owner
  - `test_insufficient_input_rejected_with_422` — `422 INSUFFICIENT_INVENTION_INPUT` on empty draft
  - `test_analyze_duplicate_prevention_force_rerun_and_get_features` — Includes completed M3 doc text, verifies `duplicate_reused == True` on repeat call, `force_rerun == True` fresh analysis, owner/admin `200`, non-owner `403`, and legal disclaimer presence
  - `test_provider_failure_records_failed_analysis` — Verifies `502 AI_EXTRACTION_FAILED` and persisted `status == "failed"`

*(All 39 M1–M3 unit/API tests also continued to pass after M4 changes.)*

---

## 3. Blocked / Not Executed Live Integration Tests (6)

1. `tests/test_database_migrations.py::test_postgres_connectivity_and_schema_if_available` — **BLOCKED** (PostgreSQL unreachable on `127.0.0.1:5432`)
2. `tests/test_postgres_redis_integration.py::test_postgres_auth_persistence_rotation_and_reuse_integration` — **BLOCKED** (Live PostgreSQL 16 unavailable)
3. `tests/test_postgres_redis_integration.py::test_postgres_sliding_window_fallback_integration` — **BLOCKED** (Live PostgreSQL 16 unavailable)
4. `tests/test_postgres_redis_integration.py::test_redis_sliding_window_live_integration` — **BLOCKED** (Live Redis 7 unavailable)
5. `tests/test_postgres_redis_integration.py::test_postgres_m3_invention_and_document_persistence_integration` — **BLOCKED** (Live PostgreSQL 16 unavailable)
6. `tests/test_postgres_redis_integration.py::test_postgres_m4_analysis_and_features_persistence_integration` — **BLOCKED** (Live PostgreSQL 16 unavailable)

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
