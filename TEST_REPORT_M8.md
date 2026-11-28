# IPR Guide — M8 Test Report

**Backend Test Command:** `.\.venv\Scripts\python.exe -m pytest -v -rs` (inside `F:\Udit Minor 1\IPR-Guide\backend`)  
**Alembic Verification:** `.\.venv\Scripts\python.exe -m alembic history` & `alembic upgrade head --sql`  
**Frontend Build / Typecheck Command:** `npm.cmd run build` (`tsc -b && vite build` inside `F:\Udit Minor 1\IPR-Guide\frontend`)  
**Execution Date:** 2026-11-25

---

## 1. Exact Summary Counts

### Backend (`pytest -v -rs`, Duration: `125.01s`)
| Category | Count | Details |
|---|---|---|
| **Total Collected** | **85** | Full M1–M8 backend suite (`80` M1–M7 tests + `5` net new M8 tests) |
| **Passed** | **75** | All 71 M1–M7 unit/API tests + 4 new M8 unit/API tests (`test_m8_admin_api.py` 2, `test_m8_learning_api.py` 1, `test_m8_support_api.py` 1) |
| **Failed** | **0** | Verified after final Task 4 security test additions |
| **Skipped / Blocked / Not Executed** | **10** | `9` PostgreSQL 16 tests (`test_database_migrations.py` 1 + `test_postgres_redis_integration.py` 8, including M8 `test_postgres_m8_admin_learning_and_support_integration`) + `1` Redis 7 live test (`5432`/`6379` closed); SQLite was **not** substituted |

### M7 → M8 Count & OpenAPI Reconciliation
- **OpenAPI Endpoints (`22` HTTP operations across `19` unique URL paths):** The FastAPI OpenAPI spec exposes **22 M8 HTTP operations** (`6` Admin + `8` Learning + `5` User Support + `3` Admin Support). Earlier summary reporting cited `19` because 3 paths expose both `GET` and `POST` (`/api/v1/learning/bookmarks`, `/api/v1/learning/progress`, `/api/v1/support/tickets`).
- **Pytest Delta (`80 -> 85`, `+5` net new tests):** `+2` in `tests/test_m8_admin_api.py`, `+1` in `tests/test_m8_learning_api.py`, `+1` in `tests/test_m8_support_api.py`, `+1` in `tests/test_postgres_redis_integration.py::test_postgres_m8_admin_learning_and_support_integration` (`skipped`). `tests/test_models.py` already contained `2` test functions in M7 and was updated in place to assert `24` tables.

### External APIs, Learn IPR Sources & Live Integration Scope (Honesty Notice)
- **Unit & API Tests with In-Memory SQLAlchemy Session Doubles + Mocked HTTP (`httpx.MockTransport`):** M1–M8 functional tests use an isolated test double (never SQLite) and mocked external AI/research HTTP responses (`GEMINI_API_KEY` blank).
- **Learn IPR Sources (`backend/app/data/learn_ipr_topics.py`):** All 12 curated topics reference official WIPO / CGPDTM (IP India) / Copyright Office India URLs (`last_reviewed = 2026-01`, `verification_status` marked `official_guidance` or `introductory_educational`) under `LEARN_IPR_DISCLAIMER`, **without live HTTP fetching or scraping of external destination pages** — external URL availability and claim-by-claim live source support are **not independently verified via live web fetch**.
- **Live PostgreSQL & Redis Tests:** All 10 tests requiring live PostgreSQL 16 or Redis 7 are cleanly reported as `SKIPPED` (`BLOCKED/NOT EXECUTED`).

### Alembic Migration Verification
- `alembic history` confirmed linear chain `<base> -> 0001_initial_schema -> 0002_m3_inventions_documents -> 0003_m4_feature_extraction -> 0004_m5_prior_art_discovery -> 0005_m6_comparison_gaps -> 0006_m7_reports -> 0007_m8_admin_learning_support (head)`.
- `alembic upgrade head --sql` exited `0` (`ALEMBIC_SQL_OK`), generating valid `PostgresqlImpl` DDL for all 24 tables (`test_models.py` asserts all 24 tables & foreign keys). Live execution (`alembic upgrade head`) remains **BLOCKED** until PostgreSQL 16 is running.

### Frontend (`tsc -b && vite build`, Duration: `1m 3s`)
- **Status:** **PASSED (`exit code 0`, `0` TypeScript or Vite bundling errors)** — `1711` modules transformed (`dist/index.html` `0.48 kB`, `dist/assets/index-K4v3OaQG.css` `22.49 kB`, `dist/assets/index-BFDt_XLW.js` `425.23 kB`).

---

## 2. Newly Added M8 Tests Passing (4 + updated `test_models.py`)

- **`tests/test_m8_admin_api.py` (2 passed):**
  - `test_admin_rbac_stats_user_management_last_admin_and_no_secret_leak` — `401` unauthenticated across all 6 admin endpoints (`GET /admin/dashboard`, `GET /admin/users`, `GET /admin/users/{user_id}`, `PATCH /admin/users/{user_id}/role`, `PATCH /admin/users/{user_id}/status`, `GET /admin/activity`), `403` non-admin across all 6 `/admin/*` routes, live DB count statistics matching actual rows, user search/detail/dashboard/activity checks verifying zero leakage of `password_hash`/`token_hash`/`argon2`, self-modification blocking (`400`), role promotion/demotion with refresh-token revocation, account deactivation, and `AdminActivityLog` recording
  - `test_last_admin_protection_blocks_demotion_and_deactivation` — Blocks demoting or deactivating the last remaining active admin with HTTP `409 LAST_ADMIN_PROTECTED`
- **`tests/test_m8_learning_api.py` (1 passed):**
  - `test_learn_ipr_topics_search_progress_and_bookmark_isolation` — `401` unauthenticated, 12 curated topics returned, search + level filters, categories, topic detail + authoritative IP India/WIPO citations + related topics + `404` invalid slug, per-user progress isolation, bookmark creation/listing/deletion, and cross-user bookmark deletion rejection (`404`)
- **`tests/test_m8_support_api.py` (1 passed):**
  - `test_support_ticket_lifecycle_ownership_attachments_and_admin_triage` — `401` unauthenticated, ticket creation (`TKT-...`, `'Open'`), user-scoped ticket listing, cross-user `403` isolation on view, reply, and attachment upload, `403` user rejection across all 3 `/admin/support/*` endpoints (`GET`, `PATCH`, `POST`), validated `.txt` upload with `..` traversal stripping + zero `support_uploads` disk path leakage vs `400` spoofed PE (`MZ\x90\x00`) binary rejection, and admin status/assignment/reply logging into `AdminActivityLog`
- **`tests/test_models.py` (2 passed):** Updated `EXPECTED_TABLES` to assert all 24 PostgreSQL tables.

---

## 3. Blocked / Not Executed Live Integration Tests (10)

1. `tests/test_database_migrations.py::test_postgres_connectivity_and_schema_if_available` — **BLOCKED** (PostgreSQL unreachable on `127.0.0.1:5432`)
2. `tests/test_postgres_redis_integration.py::test_postgres_auth_persistence_rotation_and_reuse_integration` — **BLOCKED** (Live PostgreSQL 16 unavailable)
3. `tests/test_postgres_redis_integration.py::test_postgres_sliding_window_fallback_integration` — **BLOCKED** (Live PostgreSQL 16 unavailable)
4. `tests/test_postgres_redis_integration.py::test_redis_sliding_window_live_integration` — **BLOCKED** (Live Redis 7 unavailable)
5. `tests/test_postgres_redis_integration.py::test_postgres_m3_invention_and_document_persistence_integration` — **BLOCKED** (Live PostgreSQL 16 unavailable)
6. `tests/test_postgres_redis_integration.py::test_postgres_m4_analysis_and_features_persistence_integration` — **BLOCKED** (Live PostgreSQL 16 unavailable)
7. `tests/test_postgres_redis_integration.py::test_postgres_m5_discovery_persistence_integration` — **BLOCKED** (Live PostgreSQL 16 unavailable)
8. `tests/test_postgres_redis_integration.py::test_postgres_m6_comparison_and_gaps_persistence_integration` — **BLOCKED** (Live PostgreSQL 16 unavailable)
9. `tests/test_postgres_redis_integration.py::test_postgres_m7_report_persistence_and_download_integration` — **BLOCKED** (Live PostgreSQL 16 unavailable)
10. `tests/test_postgres_redis_integration.py::test_postgres_m8_admin_learning_and_support_integration` — **BLOCKED** (Live PostgreSQL 16 unavailable)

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
