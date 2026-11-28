# IPR Guide — M9 Test & Verification Report (`M9.1`–`M9.6` Final Closure)

**Milestones Covered:**
- **M9.1:** Unified Async Analysis Pipeline (Backend Orchestration, Recovery & Frontend Polling/Retry/History UI)
- **M9.2.1:** Standalone Patent Search (`GET /api/v1/search` + `/search` UI)
- **M9.2.2:** My Reports & Interactive Report Preview (`GET /api/v1/reports`, extended `GET /api/v1/reports/{id}`, `/reports`, `ReportPreviewModal`)
- **M9.3:** User Profile, Change Password, Forgot/Reset Password & Sliding-Window Rate-Limit UX (`/profile`, `/forgot-password`, `/reset-password`, `useRateLimitCooldown`, CORS/exception fixes)
- **M9.4:** Admin Data-Source Governance & Operational System Logs (`/admin/data-sources`, `/admin/system-logs`, Alembic `0009`, runtime overrides, SSRF & secret/path scrubbing)
- **M9.5:** Frontend Component Testing & Quality Assurance (`vitest` + React Testing Library + `jsdom` + V8 coverage + `frontend/TESTING.md`)
- **M9.6:** Final M9 Integration (M9.1 Unified Pipeline UI + `/analyses`), Cross-Module Regression QA & Stage M9 Closure (`M9_FINAL_COMPLETION_REPORT.md`)

**Backend Test Command:** `.\.venv\Scripts\python.exe -m pytest -v -rs` (inside `F:\Udit Minor 1\IPR-Guide\backend`)  
**Targeted Backend Suites:** `tests/test_m9_pipeline_api.py` (`5 passed`), `tests/test_m9_search_api.py` (`3 passed`), `tests/test_m9_reports_api.py` (`2 passed`), `tests/test_m9_profile_reset_api.py` (`3 passed`), `tests/test_m9_admin_sources_logs_api.py` (`3 passed`)  
**Frontend Test Commands:** `npm.cmd run test` & `npm.cmd run test:coverage` (inside `F:\Udit Minor 1\IPR-Guide\frontend`)  
**Frontend Build Command:** `npm.cmd run build` (`tsc -b && vite build` inside `F:\Udit Minor 1\IPR-Guide\frontend`)  
**Alembic Verification:** `.\.venv\Scripts\python.exe -m alembic history` & `alembic upgrade head --sql`  
**Execution Date:** 2026-11-28

---

## 1. Exact Summary Counts

### Backend (`pytest -v -rs`, Duration: `201.55s` / `0:03:21`)
| Category | Count | Details |
|---|---|---|
| **Total Collected** | **102** | Full `M1`–`M8` (`85`) + `M9.1` (`5` unit/API + `1` PG int) + `M9.2.1` (`3` search API) + `M9.2.2` (`2` reports/preview API) + `M9.3` (`3` profile/reset/429 tests) + `M9.4` (`3` data-source/health/log tests) |
| **Passed** | **91** | All `75` M1–M8 unit/API tests + `5` M9.1 + `3` M9.2.1 + `2` M9.2.2 + `3` M9.3 + `3` M9.4 tests |
| **Failed** | **0** | Verified cleanly on final M9.6 regression run |
| **Skipped / Blocked / Not Executed** | **11** | `1` Alembic PG schema check + `9` PostgreSQL persistence tests (`auth`, `pg_rate_limit`, `M3`–`M9.1`) + `1` Redis live sliding-window test (`5432`/`6379` unavailable); SQLite was **not** substituted |

### Frontend (`npm.cmd run test`, `npm.cmd run test:coverage` & `npm.cmd run build`)
- **Vitest Test Suite (`npm.cmd run test`):** **PASSED (`9` files passed, `37` tests collected, `37` passed, `0` failed, `0` skipped, Duration: `40.14s`)**.
- **V8 Code Coverage (`npm.cmd run test:coverage`):**
  - **All Files:** **82.05%** Statements | **79.82%** Branches | **57.39%** Functions | **82.05%** Lines (targets `>= 60%` statements & `>= 55%` branches exceeded).
  - Detailed breakdown documented in `frontend/TESTING.md`.
- **Production Bundle (`tsc -b && vite build`):** **PASSED (`exit code 0`, `0` errors)** — `1725` modules transformed (`dist/index.html` `0.48 kB`, `dist/assets/index-CfLyVBsV.css` `27.30 kB`, `dist/assets/index-BlQh5bnv.js` `537.67 kB`).

### M9.3 Password Reset Delivery Limitation Notice
- `POST /api/v1/auth/forgot-password` hashes and persists a single-use `PasswordResetToken` in PostgreSQL (`password_reset_tokens`) with a non-enumerating `200 OK` message. No external SMTP/email server is configured in `backend/`, and tokens are never leaked in HTTP responses or browser logs. `ResetPasswordPage.tsx` reads `?token=...` query parameters cleanly and allows pasting a dev token directly when no email server is present.

### External Research & AI Verification Honesty Notice
- **Mocked HTTP Tests Only:** Standalone search (`OpenAlex`, `Crossref`, `arXiv`), M9.4 provider health checks (`OpenAlex`, `Crossref`, `arXiv`, `PatentsView`), and pipeline M4–M6 adapters were verified using `httpx.MockTransport` mocked responses and the offline `Demo Patent Corpus` (`PATENTSVIEW_API_KEY` blank -> reported explicitly as `not_configured` / `disabled`). Live network verification against external OpenAlex/Crossref/arXiv/PatentsView APIs has **not** been executed in pytest.

### Alembic Migration (`0009_m9_admin_sources_logs_meta`)
- `alembic history` confirmed linear chain `<base> -> ... -> 0008_m9_pipeline_orchestration -> 0009_m9_admin_sources_logs_meta (head)`.
- `alembic upgrade head --sql` exited `0` (`ALEMBIC_EXIT:0`), generating valid `PostgresqlImpl` DDL adding `last_health_checked_at`, `last_health_error`, range check constraints (`ck_data_sources_max_results`, `ck_data_sources_timeout_seconds`) on `data_sources`, `ix_system_logs_module` on `system_logs`, and idempotent canonical provider seeds.
- **Live execution (`alembic upgrade head`):** **BLOCKED** until PostgreSQL 16 is running.

---

## 2. M9.1 Pipeline Architecture & Execution Lifecycle

- **Service (`app/services/analysis_orchestrator.py`):** Coordinates M3 input validation, M4 `analysis_service.run_feature_extraction_analysis`, M5 `discovery_service.discover_prior_art`, M6 `comparison_service.run_invention_comparison`, and optional M7 `report_service.generate_invention_report`.
- **Execution Mechanism (Honest Durability Notice):** Runs asynchronously inside the FastAPI process via `FastAPI BackgroundTasks` with per-invention `asyncio.Lock` concurrency guards and stage checkpoints committed to PostgreSQL (`SessionLocal`). It is **not** a distributed broker queue (like Celery/RQ); orphaned `'queued'`/`'processing'` jobs exceeding `pipeline_stale_timeout_seconds` (`900s` default) or interrupted across server restarts are automatically marked `'failed'` by `recover_stale_pipelines(...)` so users can safely retry or start a new run.
- **Monotonic Stage Map:**
  1. `queued` (`0%`)
  2. `validating_documents` (`10%`)
  3. `extracting_features` (`30%`)
  4. `discovering_prior_art` (`50%`)
  5. `comparing_results` (`75%`)
  6. `generating_report` (`90%` — skipped cleanly when `generate_report=false`)
  7. `completed` (`100%`; final `status` = `'completed'`, `'completed_with_warnings'`, or `'failed'`)

---

## 3. Newly Added M9.1 Tests Passing (`tests/test_m9_pipeline_api.py`, 5 passed)

1. `test_m9_pipeline_full_execution_with_pdf_and_status_and_history`:
   - Rejects unauthenticated calls (`401`) on all 4 endpoints (`POST /analyses`, `GET /analyses`, `GET /analyses/{id}/status`, `POST /analyses/{id}/retry`)
   - Starts pipeline (`202`), reaches `100%`, generates ReportLab PDF, validates `GET /analyses/{id}/status` fields + zero secret leakage
   - Enforces ownership (`403` cross-user, `404` unknown ID), user-scoped history + admin `all_users=true` + pagination, legacy M4 `/analyses/{id}` compatibility, and `409 RETRY_NOT_ELIGIBLE` on completed runs
2. `test_m9_stage_order_monotonic_progress_and_without_pdf`:
   - Asserts strict transition sequence `(validating_documents, 10) -> (extracting_features, 30) -> (discovering_prior_art, 50) -> (comparing_results, 75) -> (completed, 100)` when `generate_report=False` with 0 PDF files created
3. `test_m9_optional_provider_failure_records_warnings_and_continues`:
   - Simulates OpenAlex timeout alongside working Demo Patent Corpus; pipeline completes (`completed_with_warnings`, `100%`) with recorded warning
4. `test_m9_mandatory_failure_and_retry_resume_vs_restart`:
   - Simulates failure in `discovering_prior_art` after M4 succeeds (`status='failed'`, `completed_stages=['validating_documents', 'extracting_features']`) → `prepare_retry` sets `retry_mode='resumed'` from `'discovering_prior_art'`, reuses M4 outputs cleanly, preserves `execution_history`, and completes
   - Simulates early mandatory M4 `AIProviderError` failure → `prepare_retry` sets `retry_mode='restarted'` from `'validating_documents'` at `0%`
5. `test_m9_duplicate_active_prevention_and_stale_job_recovery`:
   - Blocks concurrent start on active invention pipeline with `409 PIPELINE_ALREADY_ACTIVE`, simulates worker crash past `pipeline_stale_timeout_seconds`, confirms `/status` recovers stale job to `'failed'`, and verifies new pipeline run succeeds cleanly

---

## 4. Blocked / Not Executed Live Integration Tests (11)

1. `tests/test_database_migrations.py::test_postgres_connectivity_and_schema_if_available` — **BLOCKED** (PostgreSQL offline)
2. `tests/test_postgres_redis_integration.py::test_postgres_auth_persistence_rotation_and_reuse_integration` — **BLOCKED**
3. `tests/test_postgres_redis_integration.py::test_postgres_sliding_window_fallback_integration` — **BLOCKED**
4. `tests/test_postgres_redis_integration.py::test_redis_sliding_window_live_integration` — **BLOCKED** (Redis offline)
5. `tests/test_postgres_redis_integration.py::test_postgres_m3_invention_and_document_persistence_integration` — **BLOCKED**
6. `tests/test_postgres_redis_integration.py::test_postgres_m4_analysis_and_features_persistence_integration` — **BLOCKED**
7. `tests/test_postgres_redis_integration.py::test_postgres_m5_discovery_persistence_integration` — **BLOCKED**
8. `tests/test_postgres_redis_integration.py::test_postgres_m6_comparison_and_gaps_persistence_integration` — **BLOCKED**
9. `tests/test_postgres_redis_integration.py::test_postgres_m7_report_persistence_and_download_integration` — **BLOCKED**
10. `tests/test_postgres_redis_integration.py::test_postgres_m8_admin_learning_and_support_integration` — **BLOCKED**
11. `tests/test_postgres_redis_integration.py::test_postgres_m9_pipeline_orchestration_integration` — **BLOCKED** (PostgreSQL offline)

---

## 5. Newly Added M9.2.1 Standalone Search Tests (`tests/test_m9_search_api.py`, 3 passed)

1. `test_m9_search_unauthenticated_and_validation_checks`:
   - Rejects unauthenticated `GET /api/v1/search` (`401`)
   - Validates empty, whitespace-only, 1-char, and >300-char `q` values (`422 INVALID_SEARCH_QUERY`)
   - Validates invalid provider name (`400 INVALID_SEARCH_PROVIDER`) and comma-only `providers` (`422`)
   - Enforces `limit` (`1..50`) and `page` (`1..20`) bounds (`422`)
2. `test_m9_search_success_dedup_invalid_url_filtering_and_no_invention_created`:
   - Tests concurrent search across mocked `OpenAlex`, `Crossref`, `arXiv`, `Demo Patent Corpus`, and disabled `PatentsView` (`status='disabled'`)
   - Verifies cross-source DOI deduplication, invalid `javascript:alert(1)` URL stripping (`source_url=None` + `metadata_limitations`), preliminary algorithmic relevance disclaimer, `?providers=arxiv` filtering, and zero `Invention`/DB mutations
3. `test_m9_search_provider_isolation_rate_limit_timeout_and_empty_results`:
   - Verifies provider isolation across `rate_limited` (`429`), `failed` (`503`), `timeout`, and healthy `Demo Patent Corpus` (`success`)
   - Confirms credential/API-key redaction in `error_detail`, plus honest empty-result response (`total=0`, `results=[]`, `status='empty'`) without fabricated patent entries

---

## 6. Newly Added M9.2.2 My Reports & Interactive Preview Tests (`tests/test_m9_reports_api.py`, 2 passed)

1. `test_m9_my_reports_listing_filtering_pagination_and_isolation`:
   - Rejects unauthenticated `GET /api/v1/reports` (`401`)
   - Verifies strict user scoping (`User A` sees 3 reports, `User B` sees 1), newest-first sorting (`generated_at DESC, report_version DESC`), associated `invention_title`, pagination (`limit=2&offset=1`), `invention_id` and `q` filters, zero `file_key` leakage, and `403` isolation on cross-user invention filtering or unauthorized `all_users=true`
2. `test_m9_preview_legacy_missing_snapshots_download_and_delete`:
   - Generates report saving canonical Sections A–K inside `report_snapshot`
   - Asserts `GET /api/v1/reports/{id}` returns `preview_mode='full_snapshot'` with canonical order `['A', ..., 'K']` without calling `generate_report_pdf_bytes`, marks missing M4–M6 stages as unavailable without fabrication, and exposes zero disk paths
   - Verifies `legacy_summary` snapshot handling with unsafe `<script>` tag stripping, `metadata_only` handling when `report_snapshot=None`, cross-user `403` on preview/download/delete, owner `%PDF` download (`nosniff`, `private, no-store`), and owner delete removing both DB record and disk PDF

---

## 7. Newly Added M9.3 Profile, Password Change, Reset & 429 Tests (`tests/test_m9_profile_reset_api.py`, 3 passed)

1. `test_m9_profile_retrieval_update_validation_and_unauthorized`:
   - Rejects unauthenticated `GET/PATCH /api/v1/users/me` and `POST /api/v1/users/me/change-password` (`401`)
   - Verifies `GET /users/me` safe response without `password_hash`, `PATCH /users/me` validation (`422`), valid profile updates (`name`, `user_category`, `organization`), and read-only email immutability
2. `test_m9_change_password_policy_incorrect_current_and_session_revocation`:
   - Verifies password strength policy (`422` cleanly serialized after `exceptions.py` `jsonable_encoder` fix for Pydantic `ValueError`), wrong current password rejection (`401`), successful update (`200`), revocation of active refresh tokens (`401` on subsequent `/auth/refresh`), and login verification with new password
3. `test_m9_forgot_reset_tokens_single_use_expired_and_rate_limit_headers`:
   - Confirms non-enumerating identical generic `200 OK` response on `POST /auth/forgot-password`
   - Verifies expired (`400 INVALID_RESET_TOKEN`), unknown (`400`), short (`422`), valid single-use (`200`), and replayed (`400`) reset tokens
   - Triggers HTTP `429` via sliding-window limiter and validates `Retry-After`, `X-RateLimit-Remaining: 0`, and `details.retry_after_seconds`

---

## 8. Newly Added M9.4 Admin Data-Source & Operational Log Tests (`tests/test_m9_admin_sources_logs_api.py`, 3 passed)

1. `test_m9_data_sources_rbac_update_validation_ssrf_guard_and_runtime_disable`:
   - Rejects unauthenticated (`401`) and ordinary-user (`403`) requests across `GET/PATCH /admin/data-sources*` and `POST /admin/data-sources/{id}/health-check`
   - Bootstraps the 5 canonical providers (`openalex`, `crossref`, `arxiv`, `patentsview`, `demo_patent_corpus`) without leaking raw API keys
   - Enforces `extra="forbid"` SSRF/key-immutability guards (rejecting `base_url` / `provider_key` mutations and out-of-range `max_results`/`timeout_seconds` with `422`)
   - Verifies valid admin config updates create both `AdminActivityLog` and `SystemLog` entries and govern runtime search (`GET /api/v1/search` returns `status="disabled"` when disabled)
2. `test_m9_data_sources_health_check_normalized_statuses_and_isolation`:
   - Exercises normalized outcomes (`healthy`, `degraded` on HTTP 429, `unavailable` on HTTP 503 with zero stack-trace/secret leaks, `disabled`, `not_configured` when `PATENTSVIEW_API_KEY` missing, and offline local `demo_patent_corpus` health check)
   - Confirms re-enabling does not falsely mark a provider `"healthy"` without a probe
3. `test_m9_system_logs_rbac_filters_pagination_date_range_and_secret_path_redaction`:
   - Verifies `401`/`403` RBAC on `GET /admin/system-logs` and `GET /admin/system-logs/{log_id}`
   - Validates newest-first pagination, `level`, `module`, `q`, `start_date`/`end_date`, and `422 INVALID_DATE_RANGE`
   - Verifies complete redaction of credentials, `Bearer` JWTs, `X-Api-Key`, `password`, `reset_token`, Windows/Unix local paths, and inline stack traces in both list and detail payloads

---

## 9. Newly Added M9.5 & M9.6 Frontend Vitest Suites (`frontend/src/test/*.test.tsx`, 9 files / 37 passed)

1. `api_client_and_hooks.test.tsx` (`4 passed`): in-memory access token storage, HTTP `429 Retry-After` header & `details.retry_after_seconds` extraction, API error formatting, `useRateLimitCooldown` countdown.
2. `auth.test.tsx` (`7 passed`): `AuthProvider` startup restore/unauthenticated reset/logout/local clear, `AuthPage` login/register validation & `429` countdown timer, `ForgotPasswordPage` email check/non-enumerating success/`429` cooldown, `ResetPasswordPage` URL `?token=` vs manual entry/policy/mismatch/expired token/reset.
3. `pipeline.test.tsx` (`6 passed`, added in `M9.6`): protected `/analyses` route & `Navbar` link, `UnifiedPipelineSection` start (`queued` `0%`) → polling transition → transient poll error resilience → `completed` (`100%`) + M4–M7 cache invalidation + terminal poll stop, `409` active duplicate attachment & `completed_with_warnings` / disabled PDF stage handling, failed state retry + `409 RETRY_NOT_ELIGIBLE` error guard, clean unmount polling cancellation, and `AnalysesPage` status filter, pagination, inspection panel & retry.
4. `profile.test.tsx` (`3 passed`): `ProfilePage` load error, edit validation/read-only email & role/updates, Change Password policy/wrong current password `401`/session revocation redirect to `/login`.
5. `inventions.test.tsx` (`4 passed`): `InventionDashboardPage` loading/empty/cards/filter/archive, `CreateInventionPage` validation/creation/error, `EditInventionPage` & `InventionDetailPage` (including `UnifiedPipelineSection`), `DocumentUploadSection` extension/size/PDF upload/text preview/delete.
6. `analysis_discovery_comparison.test.tsx` (`3 passed`): `AnalysisSection` AI & deterministic fallback + evidence quotes, `DiscoverySection` provider toggles/partial warnings/safe links/empty results, `ComparisonSection` `"Algorithmic Research Estimate Only"` disclaimer/top estimate/feature matches/gaps/recommendations.
7. `search_and_reports.test.tsx` (`4 passed`): `PatentSearchPage` validation/results/provider failures/pagination/no invention mutation, `ReportSection` generate/retry/download/delete, `MyReportsPage` search/pagination/empty, `ReportPreviewModal` canonical/`metadata_only`/Escape close/error states.
8. `admin_governance_logs.test.tsx` (`4 passed`): `<AdminRoute>` redirects (`401`/`403` equivalents) & `Navbar` hiding for non-admins, `AdminDashboardPage` stats & user governance, `AdminDataSourcesPage` API-key badge/edit modal/enable-disable confirm/health check, `AdminSystemLogsPage` severity/module/search/pagination/sanitized `[REDACTED]` detail modal/empty/error states.
9. `learn_and_support.test.tsx` (`2 passed`): `LearnIprPage` search/category/bookmark toggle & `LearnTopicDetailPage` WIPO link/completion progress, `SupportCenterPage` labeled form/ticket create/reply/attachment error handling.

---

## 10. Scope & Remaining Infrastructure Limitations (M9 Closed — Next: M10)
- Strictly completed **M9.1–M9.6**. **M10** remains untouched; `F:\Udit Minor 1\space.md` remains unmodified.
- **PostgreSQL 16 & Redis 7 Unavailable on Host:** Live execution of migrations `0001`–`0009` and the 11 DB/Redis integration tests remain blocked until services are started (addressed in **M10**).
- **Live External Providers:** External provider health checks and search calls ran cleanly under `httpx.MockTransport`; live internet connectivity to OpenAlex/Crossref/arXiv/PatentsView was not executed.
- **Operational History:** `GET /api/v1/admin/system-logs` surfaces persisted PostgreSQL `system_logs` rows only; console-only logs emitted before DB persistence are not backfilled.




