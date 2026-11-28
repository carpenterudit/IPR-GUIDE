# IPR Guide — Production Environment, Monitoring & Operations Guide (`M10`)

This document specifies all validated runtime environment variables, security requirements, external provider setup instructions, SMTP delivery configuration, and operational monitoring practices for **IPR Guide**.

---

## 1. Environment Configuration Blueprints

- **Development Template:** [`backend/.env.example`](file:///F:/Udit%20Minor%201/IPR-Guide/backend/.env.example)
- **Production Template:** [`.env.production.example`](file:///F:/Udit%20Minor%201/IPR-Guide/.env.production.example)

> **Never commit real `.env` files, database passwords, JWT `SECRET_KEY`, `GEMINI_API_KEY`, `PATENTSVIEW_API_KEY`, or `SMTP_PASSWORD` values to version control.**

### Production Startup Enforcement (`backend/app/core/config.py`)

When `APP_ENV=production`, FastAPI validates startup settings strictly via Pydantic v2:
- Rejects SQLite connection strings (`DATABASE_URL` and `TEST_DATABASE_URL` must be PostgreSQL).
- Rejects `DEBUG=true`.
- Rejects `"change-this"` placeholder secrets or any `SECRET_KEY` shorter than `32` characters.
- Rejects `SMTP_USE_TLS=true` combined with `SMTP_USE_SSL=true`.
- Enforces `REDIS_URL` scheme `redis://` or `rediss://`.

Generate a production `SECRET_KEY`:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

---

## 2. Key Environment Variables Reference

| Category | Variable | Production Recommendation | Notes |
|---|---|---|---|
| **App** | `APP_ENV`, `DEBUG` | `production`, `false` | Disables debug logs & enforces production checks |
| **Security** | `SECRET_KEY`, `CORS_ORIGINS`, `REFRESH_COOKIE_SECURE`, `REFRESH_COOKIE_SAMESITE` | Random 48+ char key, exact HTTPS origin(s), `true`, `lax` | Set `REFRESH_COOKIE_SECURE=true` behind TLS |
| **PostgreSQL 16** | `DATABASE_URL`, `DB_POOL_SIZE`, `DB_MAX_OVERFLOW` | `postgresql+psycopg://user:pass@postgres:5432/ipr_guide` | Sole database; SQLite prohibited |
| **Redis 7** | `RATE_LIMIT_BACKEND`, `REDIS_URL` | `redis`, `redis://redis:6379/0` | Automatic PG fallback if Redis drops |
| **AI / Gemini** | `LLM_PROVIDER`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `AI_ALLOW_FALLBACK`, `EMBEDDING_PROVIDER`, `ENABLE_GEMINI_SEMANTIC_COMPARISON` | `gemini`, valid key (or blank for deterministic), `gemini-2.5-flash`, `true` | Blank key triggers explicit `deterministic` fallback |
| **Research Sources** | `ENABLE_OPENALEX`, `ENABLE_CROSSREF`, `ENABLE_ARXIV`, `ENABLE_DEMO_PATENT_CORPUS`, `ENABLE_PATENTSVIEW`, `PATENTSVIEW_API_KEY`, `POLITE_EMAIL` | `true` for free sources, `false` unless PatentsView key is issued, valid contact email | `POLITE_EMAIL` sent in OpenAlex/Crossref User-Agent |
| **Pipeline** | `PIPELINE_STALE_TIMEOUT_SECONDS` | `900` | Orphaned `queued`/`processing` jobs recovered automatically |
| **Storage** | `UPLOAD_DIR`, `REPORT_DIR`, `MAX_UPLOAD_MB` | `/app/storage/uploads`, `/app/storage/reports`, `10` | Must be private non-webroot persistent storage |
| **SMTP** | `FRONTEND_BASE_URL`, `SMTP_ENABLED`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, `SMTP_USE_TLS`, `SMTP_USE_SSL` | Real HTTPS `FRONTEND_BASE_URL`, TLS port `587` (`SMTP_USE_TLS=true`) or SSL `465` (`SMTP_USE_SSL=true`) | Password-reset link embeds `?token=...` |

---

## 3. Enabling Optional Live Integrations

### 3.1 Google Gemini API (`GEMINI_API_KEY`)
1. Obtain a Gemini API key from Google AI Studio (`gemini-2.5-flash` and `text-embedding-004`).
2. Set `GEMINI_API_KEY` in `.env` (leave `AI_ALLOW_FALLBACK=true` for resilience during transient 429/5xx errors).
3. Optional semantic embeddings/comparison: set `EMBEDDING_PROVIDER=gemini` and `ENABLE_GEMINI_SEMANTIC_COMPARISON=true`.
4. All AI outputs remain verified against source quotes (`_is_evidence_grounded`) and never replace legal advice.

### 3.2 OpenAlex, Crossref, arXiv & PatentsView
- **OpenAlex, Crossref, arXiv:** Require **no API key**; outbound HTTPS access from the backend container/host plus a polite `POLITE_EMAIL` is sufficient.
- **USPTO PatentsView:** Disabled by default (`ENABLE_PATENTSVIEW=false`). To enable live patent queries, request a PatentsView API key and set `PATENTSVIEW_API_KEY` + `ENABLE_PATENTSVIEW=true`.
- Admins can monitor and tune enabled state, bounded `max_results` (`1–25`), and `timeout_seconds` (`2–60`) via **Admin → Data Sources** (`/admin/data-sources`), plus run allowlisted bounded health checks.

### 3.3 SMTP Password Reset Delivery
- Implemented in [`backend/app/services/email_service.py`](file:///F:/Udit%20Minor%201/IPR-Guide/backend/app/services/email_service.py) and invoked asynchronously from `POST /api/v1/auth/forgot-password`.
- Set `SMTP_ENABLED=true`, `SMTP_HOST`, `SMTP_PORT` (`587` with `SMTP_USE_TLS=true` or `465` with `SMTP_USE_SSL=true`), `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, and `FRONTEND_BASE_URL`.
- Reset tokens expire after `PASSWORD_RESET_EXPIRE_MINUTES` (`15` default), are stored SHA-256 hashed in `password_reset_tokens`, are single-use, and are scrubbed from application and `system_logs` records (`?token=***`).

---

## 4. Logging, Redaction & Monitoring

- **Health Monitoring:** Poll `GET /api/v1/health` (returns `200 healthy` when Postgres + Redis are up, `200 degraded` if Redis is down, `503 unhealthy` if Postgres is unavailable).
- **Redacted Logging (`backend/app/core/logging.py`):** Automatically masks database credentials, Redis credentials, `Bearer` tokens, `X-Api-Key`, `SECRET_KEY`, `GEMINI_API_KEY`, `PATENTSVIEW_API_KEY`, `SMTP_PASSWORD`, `?token=...` query parameters, stack traces, and local filesystem paths both on console output and inside `/admin/system-logs`.
- **Rate-Limit Visibility:** Auth endpoints emit standard headers (`Retry-After`, `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`) exposed via CORS `expose_headers`.
