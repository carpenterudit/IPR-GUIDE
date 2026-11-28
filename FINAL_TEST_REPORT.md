# IPR Guide — Final Test & Verification Report (`M1`–`M10`)

**Execution Date:** 2026-11-28  
**Milestone:** **M10 — Final Project Completion, End-to-End Integration & Production Readiness**  
**Honest Verification Status:** **IMPLEMENTATION COMPLETE — EXTERNAL LIVE VERIFICATION PENDING**

---

## 1. Exact Test, Coverage & Build Summary

| Check | Scope & Command | Passed | Skipped | Failed | Notes / Timing |
|---|---|---|---|---|---|
| **Backend Bytecode Compile** | `.\.venv\Scripts\python.exe -m compileall -q app tests` | Exit `0` | — | `0` | All Python modules & test suites compiled cleanly |
| **Backend Full Regression (`pytest`)** | `.\.venv\Scripts\python.exe -m pytest -v -rs` (`110` collected) | **99** | **11** | **0** | Duration `146.36s` (`0:02:26`). `11` live PG16/Redis7 tests cleanly skipped (`BLOCKED/NOT EXECUTED`), zero SQLite fallback |
| **Alembic PostgreSQL DDL Check** | `.\.venv\Scripts\alembic.exe heads` & `alembic upgrade head --sql` | Exit `0` | — | `0` | Linear chain `0001_initial_schema` → `0009_m9_admin_sources_logs_meta (head)`; live execution awaits PG16 |
| **Frontend Vitest Suite** | `npm.cmd run test -- --reporter=verbose` (`9` test files) | **37** | **0** | **0** | Duration `110.64s` (`tests 20.02s`). Uses `jsdom` + controlled `vi.spyOn` API doubles |
| **Frontend V8 Coverage** | `npm.cmd run test:coverage` | **37/37** | **0** | **0** | **82.05%** Stmts \| **79.82%** Branches \| **57.39%** Funcs \| **82.05%** Lines (`App.tsx` `100%`, `Navbar.tsx` `100%`) |
| **Frontend Production Bundle** | `npm.cmd run build` (`tsc -b && vite build`) | Exit `0` | — | `0` | Duration `53.62s`, **`1725`** modules transformed (`dist/index.html 0.48 kB`, `index-CfLyVBsV.css 27.30 kB`, `index-BnhKpVaK.js 537.69 kB`) |

---

## 2. Newly Added M10 Verification Suites (`8` New Tests, All Passed)

1. **`tests/test_m10_smtp_and_config.py` (`4 passed`):**
   - `test_m10_production_config_and_smtp_tls_ssl_validation`: Rejects simultaneous `SMTP_USE_TLS=true` + `SMTP_USE_SSL=true`, `APP_ENV=production` + `DEBUG=true`, and `< 32`-char `SECRET_KEY`.
   - `test_m10_logging_masks_smtp_password_and_reset_url_tokens`: Verifies `redact_sensitive_text` and `sanitize_log_metadata` strip `smtp_password` and `?token=...` query strings.
   - `test_m10_email_service_disabled_tls_dispatch_and_failure_isolation`: Verifies disabled mode, misconfigured blank host handling, mocked TLS `smtplib.SMTP` dispatch with encoded `/reset-password?token=...`, and `SMTPException` safety.
   - `test_m10_forgot_password_endpoint_smtp_integration_and_no_secret_leak`: Verifies `/api/v1/auth/forgot-password` generic non-enumerating `200 OK`, single-use `PasswordResetToken` persistence, redacted `SystemLog` warning when SMTP fails, and zero credential/token leakage.

2. **`tests/test_m10_security_and_legal_audit.py` (`4 passed`):**
   - `test_m10_postgresql_only_driver_enforced`: Confirms SQLAlchemy `engine.dialect.name == "postgresql"` and zero SQLite URL.
   - `test_m10_every_protected_api_route_requires_authentication`: Iterates every registered FastAPI OpenAPI operation dynamically and asserts `HTTP 401` across all protected routes (`>= 60` routes).
   - `test_m10_every_admin_route_rejects_ordinary_user_with_403`: Asserts all **15** `/api/v1/admin/*` operations reject non-admin users with `HTTP 403`.
   - `test_m10_legal_and_model_estimate_disclaimers_preserved`: Audits `PRELIMINARY_RESEARCH_DISCLAIMER`, `SIMILARITY_SCORE_DISCLAIMER`, `GAP_LEGAL_DISCLAIMER`, and `LEARN_IPR_DISCLAIMER` (`>= 12` topics).

---

## 3. Skipped / Blocked Live Infrastructure & Mock-Only Boundary Ledger

| Test / Integration Area | Classification | Reason |
|---|---|---|
| Live PostgreSQL 16 (`10` skipped backend tests: `test_postgres_connectivity_and_schema_if_available` + `9` PG persistence tests) | **Skipped / Blocked** | `psql` / `docker` absent and `127.0.0.1:5432` offline on host (`NOT TESTED LIVE`) |
| Live Redis 7 sliding-window test (`1` skipped backend test: `test_redis_sliding_window_live_integration`) | **Skipped / Blocked** | `redis-server` / `docker` absent and `127.0.0.1:6379` offline (`NOT TESTED LIVE`) |
| Gemini API, OpenAlex, Crossref, arXiv, PatentsView HTTP probes & searches | **Mocked (`httpx.MockTransport`) & Fallback Verified** | External keys blank / live external calls excluded from CI unit runs (`NOT LIVE VERIFIED`) |
| SMTP Password-Reset Email Delivery | **Mocked (`smtplib.SMTP`) Verified** | Real SMTP credentials/host not present on machine (`NOT LIVE VERIFIED`) |
| Docker Multi-Container Compose Stack | **Static Artifacts & Config Verified** | `docker` CLI absent on host (`NOT RUNTIME EXECUTED ON HOST`) |
