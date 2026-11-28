# IPR Guide — M2 Test Report

**Test Command:** `.\.venv\Scripts\python.exe -m pytest -v -rs` (inside `F:\Udit Minor 1\IPR-Guide\backend`)  
**Execution Date:** 2026-11-25  
**Duration:** `48.32s`

---

## 1. Exact Summary Counts

| Category | Count | Details |
|---|---|---|
| **Total Collected** | **35** | Full M1 + M2 test suite |
| **Passed** | **31** | All unit, security, rate-limit logic, RBAC, and FastAPI endpoint tests |
| **Failed** | **0** | Initial failure on missing `X-RateLimit-*` headers during `401` exceptions was fixed and re-verified |
| **Skipped (Blocked / Not Executed)** | **4** | Live PostgreSQL 16 (3 tests) and live Redis 7 (1 test) unavailable on host (`5432`/`6379` closed); SQLite was **not** substituted |

---

## 2. Executed & Passed Tests (31)

- **`tests/test_security.py` (4 passed):**
  - Argon2id hashing (`$argon2id$`) and verification
  - JWT 15-minute (`900s`) expiry and claims validation
  - Rejection of expired, tampered, and wrong-type (`refresh`) JWTs (`401`)
  - Opaque token entropy, 64-char SHA-256 hashing, and normalized account hashing
- **`tests/test_rate_limiter.py` (3 passed):**
  - Redis `ZSET` Lua sliding window allowance, `429` block with `Retry-After`, and automatic rolling-window expiry
  - Dual-scope independent enforcement (`per-IP` and `per-account`)
  - Automatic fallback to PostgreSQL `PostgresSlidingWindowBackend` when Redis raises `RedisError`
- **`tests/test_auth_api.py` (6 passed):**
  - Registration (`201`), duplicate email (`409`), login (`200`/`401`), `/api/v1/auth/me` (`200`/`401`), Argon2id storage, SHA-256 refresh storage, zero secret leakage in `system_logs`
  - Refresh token rotation (`200`), replay reuse detection revoking entire `family_id` (`401 AUTH_REFRESH_REUSE_DETECTED`), and logout revocation (`200` -> `401`)
  - Concurrent refresh requests (`ThreadPoolExecutor(max_workers=2)`): exactly one `200` and one `401`
  - RBAC enforcement (`403` for standard `user` on admin route, `200` for `admin`, `403` for deactivated user)
  - Expired refresh token (`401 AUTH_REFRESH_EXPIRED`) and single-use password reset flow (`200` -> `400` on replay)
  - Live FastAPI HTTP `429` response with `Retry-After`, `X-RateLimit-Limit`, `X-RateLimit-Remaining`, and `X-RateLimit-Reset` headers (including `X-RateLimit-*` propagation on `401` responses)
- **`tests/test_app_health.py` (5 passed):** Root, OpenAPI routes, mocked healthy `200`, Redis degraded `200`, Postgres unavailable `503`
- **`tests/test_config.py` (7 passed):** SQLite rejection, PostgreSQL URL normalization, Redis URL validation, CORS parsing, prod `SECRET_KEY` check, log redaction
- **`tests/test_models.py` (2 passed):** All 16 tables on `Base.metadata`, PostgreSQL `UUID`/`JSONB`/FKs
- **`tests/test_redis.py` (3 passed):** Uninitialized ping, connection-error degradation, clean `aclose()`
- **`tests/test_database_migrations.py::test_alembic_configuration_and_migrations_present` (1 passed)**

---

## 3. Blocked / Not Executed Live Integration Tests (4)

These 4 tests could not execute against live servers because PostgreSQL 16 and Redis 7 are not installed/running on this Windows host:

1. `tests/test_database_migrations.py::test_postgres_connectivity_and_schema_if_available` — **BLOCKED** (PostgreSQL unreachable on `127.0.0.1:5432`)
2. `tests/test_postgres_redis_integration.py::test_postgres_auth_persistence_rotation_and_reuse_integration` — **BLOCKED** (Live PostgreSQL 16 unavailable)
3. `tests/test_postgres_redis_integration.py::test_postgres_sliding_window_fallback_integration` — **BLOCKED** (Live PostgreSQL 16 unavailable)
4. `tests/test_postgres_redis_integration.py::test_redis_sliding_window_live_integration` — **BLOCKED** (Live Redis 7 unavailable)

---

## 4. Commands to Execute Pending Integration Tests

Once Docker Desktop (or local PostgreSQL 16 + Redis 7) is running:

```powershell
cd "F:\Udit Minor 1\IPR-Guide"
docker compose up -d

cd "F:\Udit Minor 1\IPR-Guide\backend"
.\.venv\Scripts\Activate.ps1
alembic upgrade head
pytest -v tests/test_database_migrations.py tests/test_postgres_redis_integration.py -rs
```
