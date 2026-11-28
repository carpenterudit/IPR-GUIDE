# IPR Guide — Final End-to-End Architecture, Security & Legal Audit (`M10`)

**Audit Date:** 2026-11-28  
**Milestone Scope:** `M1`–`M10` (Final Planned Milestone)  
**Specification Baseline:** [`space.md`](file:///F:/Udit%20Minor%201/space.md) (preserved strictly read-only)

---

## 1. Architecture & Requirements Consistency Audit (`M1`–`M10`)

- **OpenAPI Operations Verified (`app.openapi()`):** **75 HTTP operations** cleanly mounted across `/`, `/health`, `/api/v1/health`, Auth & Profile (`/auth/*`, `/users/*`), Inventions & Documents (`/inventions/*`, `/documents/*`), Feature Analysis & Unified Async Pipeline (`/inventions/{id}/analyze`, `/analyses/*`), Prior Art Discovery & Standalone Search (`/inventions/{id}/discover`, `/search`, `/search-runs/*`, `/sources/*`), Comparisons, Gaps & Recommendations (`/inventions/{id}/compare`, `/comparisons/*`, `/gaps`, `/recommendations`), PDF Reports & Preview (`/reports`, `/inventions/{id}/reports`, `/reports/{id}/download`), Administration (`/admin/dashboard`, `/users*`, `/activity`, `/data-sources*`, `/system-logs*`, `/support/tickets*`), Learn IPR (`/learning/*`), and Support (`/support/*`).
- **Frontend Route Parity (`frontend/src/App.tsx`):** Every backend domain has a matching UI page or embedded workflow section (`/login`, `/register`, `/forgot-password`, `/reset-password`, `/inventions`, `/inventions/new`, `/inventions/:id`, `/inventions/:id/edit`, `/analyses`, `/search`, `/reports`, `/learn`, `/learn/:slug`, `/support`, `/profile`, `/admin`, `/admin/data-sources`, `/admin/system-logs`).
- **Database Policy (`PostgreSQL 16` Only):** Verified via automated assertion (`engine.dialect.name == "postgresql"`), `config.py` startup validators rejecting any `sqlite` string in `DATABASE_URL` or `TEST_DATABASE_URL`, and `git`/`Select-String` repository scan confirming zero SQLite drivers or fallback DBs exist.
- **Alembic Chain:** Validated linear revision sequence `<base> -> 0001_initial_schema -> 0002_m3_inventions_documents -> 0003_m4_feature_extraction -> 0004_m5_prior_art_discovery -> 0005_m6_comparison_gaps -> 0006_m7_reports -> 0007_m8_admin_learning_support -> 0008_m9_pipeline_orchestration -> 0009_m9_admin_sources_logs_meta (head)`.

---

## 2. Defects Identified & Fixed During M10 Audit

1. **PyMuPDF `fitz` DeprecationWarning (`backend/app/services/document_processor.py`):** Replaced deprecated `import fitz` with `import pymupdf`, eliminating warning noise on every import.
2. **SMTP Password-Reset Delivery Missing (`backend/app/services/email_service.py`, `backend/app/api/v1/auth.py`):** Implemented transactional SMTP/TLS/SSL password-reset dispatch invoked safely from `POST /api/v1/auth/forgot-password` via `anyio.to_thread.run_sync`, preserving non-enumerating `200 OK` responses and logging redacted failures on `module="auth"`.
3. **Log Module Filter Drift (`backend/app/services/admin_logs_service.py`):** Aligned `_KNOWN_LOG_MODULES` with actual `SystemLog(module=...)` emitters (`ai_extraction`, `documents`, `pipeline_orchestrator`, `report`, alongside `admin`, `auth`, `comparison`, `data_sources`, `discovery`, `inventions`).
4. **Reset Token & SMTP Password Log Redaction (`backend/app/core/logging.py`, `backend/app/core/config.py`):** Added masking for `smtp_password` keys/metadata and `?token=...` query strings in logs; added production startup validation rejecting `DEBUG=true`, weak `< 32`-char `SECRET_KEY`, and conflicting `SMTP_USE_TLS=true` + `SMTP_USE_SSL=true`.
5. **Containerized Full-Stack Packaging Missing (`docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile`, `frontend/nginx.conf`):** Completed non-root hardened FastAPI Dockerfile running `alembic upgrade head`, multi-stage React/Nginx Dockerfile proxying `/api/` with forwarded IP headers, 4-service Compose stack, and `.env.production.example`.
6. **Forgot-Password UI Copy (`frontend/src/pages/ForgotPasswordPage.tsx`):** Updated post-submit notice so both SMTP-enabled deployments and offline `?token=...` testing are explained accurately without assuming SMTP is permanently absent.

---

## 3. Security Verification Checklist

| Control | Implementation & Evidence |
|---|---|
| **Unauthenticated Blocking (`401`)** | Verified programmatically across **all protected OpenAPI routes** (`test_m10_every_protected_api_route_requires_authentication`) via `HTTPBearer` dependency before touching database queries. |
| **Admin RBAC (`403`)** | Verified programmatically across all **15 `/api/v1/admin/*` operations** (`test_m10_every_admin_route_rejects_ordinary_user_with_403`) plus `<AdminRoute>` and `Navbar` gating. |
| **Resource Isolation (`403`)** | Enforced on backend via owner checks for inventions, documents, analyses, searches, comparisons, reports, learning progress/bookmarks, and support tickets. |
| **Token Security** | Argon2id password hashing; 15-min HS256 JWT access tokens in memory; 7-day `HttpOnly` SHA-256 rotating refresh cookies with reuse family revocation; hashed single-use 15-min reset tokens. |
| **Upload & SSRF Protection** | Strict `.pdf`/`.docx`/`.txt` allowlist, MIME + binary magic-byte inspection, `10 MB` cap, UUID private filenames (`is_relative_to`), `sanitize_http_url` (`http`/`https` only), `extra="forbid"` immutable data-source endpoints. |
| **Rate Limiting & `429` UX** | Redis 7 atomic ZSET Lua sliding window + PostgreSQL `auth_rate_limit_events` fallback (`per-IP` and `per-account`), emitting `Retry-After` & `X-RateLimit-*` exposed over CORS. |

---

## 4. Legal, Ethics & Product Safety Verification (`space.md` §1, §5.2, §14, §16)

Verified across backend constants (`PRELIMINARY_RESEARCH_DISCLAIMER`, `SIMILARITY_SCORE_DISCLAIMER`, `GAP_LEGAL_DISCLAIMER`, `LEARN_IPR_DISCLAIMER`), PDF Section K & footers, and React UI screens:
- Explicitly characterizes outputs as preliminary IPR research and documentation preparation — **never** legal advice, novelty verdicts, patentability guarantees, or freedom-to-operate opinions.
- Similarity percentages carry `"Model / Algorithmic Similarity Estimate"` labels; AI observations remain distinct from verified external metadata and grounded quotes; unavailable sources (`empty`, `failed`, `timeout`, `rate_limited`, `disabled`) never trigger fabricated entries.
