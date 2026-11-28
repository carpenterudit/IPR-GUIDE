# IPR Guide — Production Deployment & Operations Documentation

This document is the complete production deployment guide for **IPR Guide** targeting **Render Cloud Platform** and **Docker Compose**, preserving PostgreSQL 16, Alembic migrations, Redis 7 shared rate limiting with PostgreSQL fallback, Google Gemini AI with deterministic fallback, ReportLab PDF generation, and all security controls.

---

## 1. System Architecture

IPR Guide separates presentation, API orchestration, persistence, and rate limiting across four coordinated components:

1. **Frontend (`frontend/`, React 18 + TypeScript + Vite + Tailwind CSS)**
   - Built into static assets via `npm ci && npm run build` (`dist/`).
   - Configured via `VITE_API_BASE_URL`:
     - On **Render Static Site**, points to the deployed FastAPI HTTPS origin (normalized automatically in [`frontend/src/api/client.ts`](frontend/src/api/client.ts) to `<backend-origin>/api/v1`).
     - In **Docker Compose (`frontend/nginx.conf`)** or **local Vite dev (`frontend/vite.config.ts`)**, defaults to `/api/v1` and proxies to the backend over the private bridge network or localhost.
   - Configured with SPA fallback rewrites (`/* -> /index.html`) so nested URLs such as `/inventions/:id` and `/admin/system-logs` reload cleanly without 404 errors.

2. **Backend (`backend/`, Python 3.12 + FastAPI + Pydantic v2 + ReportLab)**
   - Binds to `0.0.0.0:$PORT` with reverse-proxy header support (`--proxy-headers --forwarded-allow-ips=*`).
   - Enforces strict startup validation in [`backend/app/core/config.py`](backend/app/core/config.py):
     - Strictly requires PostgreSQL (`postgres://`, `postgresql://`, `postgresql+psycopg://`); rejects SQLite.
     - Automatically normalizes Render's `postgres://` / `postgresql://` URLs to SQLAlchemy psycopg 3 (`postgresql+psycopg://`).
     - Enforces `DEBUG=false` and a non-placeholder `SECRET_KEY` (`>= 32` characters) when `APP_ENV=production` (or `ENVIRONMENT=production`).
     - Enforces `REFRESH_COOKIE_SECURE=true` whenever `REFRESH_COOKIE_SAMESITE=none`.
   - Security & Resilience: Argon2id password hashing, 15-minute JWT access tokens, rotating HttpOnly SHA-256 refresh cookies, single-use password reset tokens, RBAC ownership + admin controls, redacted JSON logging, and non-legal preliminary research disclaimers.

3. **Database (`PostgreSQL 16`, Managed via `Alembic`)**
   - Sole authoritative datastore across 16 relational models and 9 sequential migrations (`0001` through `0009`).
   - Hosts fallback rate-limit records in `auth_rate_limit_events` using `pg_advisory_xact_lock` when Redis is unavailable.

4. **Cache & Rate Limiting (`Redis 7` / Render Key Value)**
   - Primary atomic Sliding Window ZSET rate limiter (`backend/app/services/rate_limiter.py`).
   - Startup non-blocking degradation: if Redis is unreachable, `/api/v1/health` reports HTTP `200` with `"status": "degraded"` and rate limiting seamlessly continues via PostgreSQL.

---

## 2. Environment Variables Reference

Reference templates:
- Full production template: [`.env.production.example`](.env.production.example)
- Backend local/dev template: [`backend/.env.example`](backend/.env.example)
- Frontend template: [`frontend/.env.example`](frontend/.env.example)

### Backend Variables

| Variable | Required? | Description / Safe Default |
|---|---|---|
| `DATABASE_URL` | **Required** | PostgreSQL 16 connection URL (`postgres://`, `postgresql://`, or `postgresql+psycopg://`). SQLite is rejected. |
| `SECRET_KEY` | **Required (Prod)** | Random secret `>= 32` chars (`python -c "import secrets; print(secrets.token_urlsafe(48))"`). Placeholder `"change-this..."` is rejected when `APP_ENV=production`. |
| `APP_ENV` (alias `ENVIRONMENT`) | **Required (Prod)** | `development`, `testing`, `staging`, or `production`. Enables strict production startup checks. |
| `DEBUG` | **Required (Prod)** | Must be `false` in production. |
| `PORT` | **Platform-provided** | Listening port injected by Render (typically `10000`; defaults to `8000` in Docker/local). |
| `CORS_ORIGINS` | **Required (Prod)** | Comma-separated or JSON array of allowed frontend origins without trailing slashes (e.g. `https://ipr-guide-web.onrender.com`). |
| `FRONTEND_BASE_URL` (alias `FRONTEND_URL`) | **Required (Prod)** | Frontend HTTPS base URL used in password-reset links (e.g. `https://ipr-guide-web.onrender.com`). |
| `REFRESH_COOKIE_SECURE` | **Required (Prod)** | Must be `true` on HTTPS and when `REFRESH_COOKIE_SAMESITE=none`. |
| `REFRESH_COOKIE_SAMESITE` | **Required (Cross-Origin)** | Use `none` when Frontend and Backend sit on separate `.onrender.com` domains; use `lax` for single-origin custom domains / Nginx proxy. |
| `REDIS_URL` | **Optional (Recommended)** | `redis://...` or `rediss://...` connection URI for Redis 7 / Render Key Value. Falls back to PostgreSQL if unavailable. |
| `RATE_LIMIT_BACKEND` | Optional | `redis` (default; degrades to PostgreSQL automatically) or `postgres`. |
| `GEMINI_API_KEY` | Optional | Google Gemini API key. If omitted/empty, deterministic extractor activates automatically with diagnostic metadata. Never commit real keys. |
| `GEMINI_MODEL` | Optional | Defaults to `gemini-2.5-flash`. |
| `LLM_PROVIDER` | Optional | `gemini` (default) or `mock`. |
| `AI_ALLOW_FALLBACK` | Optional | `true` (default) keeps deterministic fallback active if Gemini quota/network errors occur. |
| `WEB_CONCURRENCY` | Optional | Uvicorn worker count (`1` recommended on Render Free/512 MB plans; `2` in Docker Compose). |
| `UPLOAD_DIR`, `REPORT_DIR` | Optional | Private non-webroot directories (`./storage/uploads`, `./storage/reports` or `/var/data/...` on Render Persistent Disk). |
| `SMTP_ENABLED`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, `SMTP_USE_TLS`, `SMTP_USE_SSL` | Optional | Configure transactional password-reset emails (`SMTP_USE_TLS` and `SMTP_USE_SSL` cannot both be `true`). |
| `ENABLE_OPENALEX`, `ENABLE_CROSSREF`, `ENABLE_ARXIV`, `ENABLE_DEMO_PATENT_CORPUS`, `ENABLE_PATENTSVIEW`, `PATENTSVIEW_API_KEY`, `POLITE_EMAIL` | Optional | Research discovery source toggles; OpenAlex, Crossref, and arXiv require no API key. |

### Frontend Variables

| Variable | Required? | Description / Safe Default |
|---|---|---|
| `VITE_API_BASE_URL` | **Required on Render Static Site** | Public HTTPS origin of the backend service (e.g. `https://ipr-guide-api.onrender.com` — `/api/v1` is appended automatically). Leave unset/blank for Docker Nginx and local Vite dev. |

---

## 3. Local Docker Startup Instructions

> Use when Docker Engine / Docker Desktop is installed. Never place `.env` secrets inside Docker images (`.dockerignore` blocks `.env`, `.env.*`, `.venv/`, `node_modules/`, and `storage/`).

```powershell
# 1. Create root .env from template and set strong secrets/passwords
Copy-Item .env.production.example .env

# 2. Build and start PostgreSQL 16, Redis 7, FastAPI backend, and Nginx frontend
docker compose up -d --build

# 3. Verify health and running containers
docker compose ps
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
```

- Frontend (Nginx + `/api/` reverse proxy + SPA fallback): `http://localhost:3000`
- Backend OpenAPI Docs: `http://127.0.0.1:8000/docs`
- Persistent Docker named volumes: `postgres_data`, `redis_data`, `backend_storage`.

---

## 4. Database Migration Instructions (Alembic + PostgreSQL 16)

All schema changes are strictly managed by Alembic (`backend/migrations/versions/0001`–`0009`).

```bash
cd backend
alembic current
alembic upgrade head
alembic heads
```

- When deploying via `backend/entrypoint.sh` (Docker) or `render.yaml` (`startCommand`), `alembic upgrade head` runs automatically before starting Uvicorn.
- **Note on Render Plans:** `render.yaml` runs `alembic upgrade head && uvicorn ...` inside `startCommand` so it works on Render Free plans (`preDeployCommand` requires a paid Compute plan). If you upgrade the web service to Starter or higher, you may move `alembic upgrade head` to `preDeployCommand`.

---

## 5. Render Cloud Platform Deployment Setup

This repository includes a verified [`render.yaml`](render.yaml) Blueprint defining:
- `ipr-guide-postgres` — Managed PostgreSQL (`postgresMajorVersion: "16"`)
- `ipr-guide-redis` — Managed Key Value store (`type: keyvalue`, Redis-compatible, private `ipAllowList: []`)
- `ipr-guide-api` — Python Web Service (`rootDir: backend`)
- `ipr-guide-web` — Static Site (`rootDir: frontend`, SPA rewrite `/* -> /index.html`)

### Option A: Blueprint Deploy (`render.yaml`)

1. Sign in to [Render Dashboard](https://dashboard.render.com) → **New +** → **Blueprint**.
2. Connect repository `https://github.com/carpenterudit/IPR-GUIDE` (`main` branch).
3. Render reads `render.yaml` and prompts for the `sync: false` variables:
   - `GEMINI_API_KEY`: Enter your Google Gemini API key (or leave blank to run deterministic extraction).
   - `CORS_ORIGINS`: Enter your Frontend Static Site URL (e.g. `https://ipr-guide-web.onrender.com`) — update right after the first deploy assigns the exact subdomain if different.
   - `FRONTEND_BASE_URL`: Same frontend URL (e.g. `https://ipr-guide-web.onrender.com`).
   - `VITE_API_BASE_URL` (on `ipr-guide-web`): Enter your Backend Web Service URL (e.g. `https://ipr-guide-api.onrender.com`).
4. Trigger a manual **Clear Build Cache & Deploy** on `ipr-guide-web` after setting `VITE_API_BASE_URL` (Vite embeds `VITE_*` variables at build time), and ensure `CORS_ORIGINS` + `FRONTEND_BASE_URL` on `ipr-guide-api` match the exact `https://...` origin of `ipr-guide-web` (no trailing slash).

### Option B: Manual Dashboard Setup Reference

If creating services individually instead of using Blueprint:

1. **PostgreSQL 16 (`New + -> PostgreSQL`)**:
   - PostgreSQL Version: `16`
   - Copy the **Internal Database URL** into backend `DATABASE_URL`.
2. **Key Value / Redis (`New + -> Key Value`)**:
   - Copy the **Internal Connection String** (`redis://...`) into backend `REDIS_URL`.
3. **Backend Web Service (`New + -> Web Service`)**:
   - **Root Directory:** `backend`
   - **Runtime:** `Python 3` (set `PYTHON_VERSION=3.12.10`)
   - **Build Command:** `pip install --upgrade pip && pip install -r requirements.txt`
   - **Start Command:** `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1 --proxy-headers --forwarded-allow-ips=*`
   - **Health Check Path:** `/api/v1/health`
   - **Cookies for `.onrender.com` split origins:** `REFRESH_COOKIE_SECURE=true`, `REFRESH_COOKIE_SAMESITE=none`
4. **Frontend Static Site (`New + -> Static Site`)**:
   - **Root Directory:** `frontend`
   - **Build Command:** `npm ci && npm run build`
   - **Publish Directory:** `dist`
   - **Environment Variable:** `VITE_API_BASE_URL=https://<your-backend-service>.onrender.com`
   - **Rewrite Rule:** Source `/*` → Destination `/index.html` → Action `Rewrite`

> **Free Tier Caveats on Render:**
> - Free Web Services spin down after 15 minutes of inactivity (first request experiences cold-start delay).
> - Free PostgreSQL instances expire 30 days after creation unless upgraded.
> - Free Key Value instances do not persist keys across restarts (safe because rate limiting falls back to PostgreSQL).
> - Container local disk (`UPLOAD_DIR`/`REPORT_DIR`) is ephemeral across deploys unless a paid Render Persistent Disk is mounted (e.g. `/var/data`).

---

## 6. Gemini AI Configuration

- Set `LLM_PROVIDER=gemini`, `GEMINI_MODEL=gemini-2.5-flash` (or another supported Gemini model), and `GEMINI_API_KEY=<your-key>` in Render Environment Settings.
- Security guarantees in [`backend/app/services/ai/gemini_provider.py`](backend/app/services/ai/gemini_provider.py) and [`backend/app/core/logging.py`](backend/app/core/logging.py):
  - API key is transmitted only via the `x-goog-api-key` header and never in URLs or logs.
  - Missing `GEMINI_API_KEY` logs a clear warning and returns explicit diagnostic metadata (`extraction_method="deterministic"`, `is_fallback=true`, `fallback_reason="GEMINI_API_KEY is not configured"`).
  - Transient 429/5xx or timeout errors retry cleanly up to `AI_MAX_RETRIES`, then fall back safely when `AI_ALLOW_FALLBACK=true`.

---

## 7. Health Check Verification

After deployment, verify:
- **Root metadata:** `GET https://<backend>.onrender.com/` → HTTP `200` (`status: "running"`)
- **Dependency health:** `GET https://<backend>.onrender.com/api/v1/health` → HTTP `200`:
  - `"status": "healthy"`, `"postgresql": "connected"`, `"redis": "connected"` when both PostgreSQL 16 and Key Value/Redis are online.
  - `"status": "degraded"`, `"postgresql": "connected"` if Redis is temporarily unavailable (rate limiting falls back cleanly to PostgreSQL).
  - HTTP `503` (`"status": "unhealthy"`) if PostgreSQL is unreachable.
- **Frontend SPA:** Reload nested URLs directly (e.g. `https://<frontend>.onrender.com/login`, `/inventions`, `/learn`) → HTTP `200`.

---

## 8. Deployment Troubleshooting

1. **Refresh token fails on page reload on Render (`401 AUTH_REQUIRED`):**
   - Because `frontend.onrender.com` and `backend.onrender.com` are cross-site under `.onrender.com`, ensure backend has `REFRESH_COOKIE_SECURE=true`, `REFRESH_COOKIE_SAMESITE=none`, and `CORS_ORIGINS=https://<frontend>.onrender.com` (exact origin, no trailing slash).
2. **Frontend hits static site instead of backend (`404` HTML response on login):**
   - Set `VITE_API_BASE_URL=https://<backend>.onrender.com` in the Render Static Site environment and re-run **Clear Build Cache & Deploy** so Vite compiles the backend URL into `dist/`.
3. **Backend boot fails with `ValidationError` on `SECRET_KEY` or `DEBUG`:**
   - Ensure `APP_ENV=production` has `DEBUG=false` and a random `SECRET_KEY` (`>= 32` chars, not containing `change-this`).
4. **Migration fails or DB unreachable (`503`):**
   - Confirm `DATABASE_URL` comes from Render's internal Postgres connection string (`fromDatabase`), PostgreSQL 16 service is running, and `alembic upgrade head` completes before Uvicorn starts.

---

## 9. GitHub Automatic Redeployment Workflow

Both Render services defined in `render.yaml` track `https://github.com/carpenterudit/IPR-GUIDE` branch `main`:
1. Push verified code changes to `main` (never pushing `.env`, secrets, `.venv`, or `node_modules`).
2. Render's GitHub webhook automatically triggers:
   - Backend rebuild (`pip install -r requirements.txt`), Alembic migration check (`alembic upgrade head`), zero-downtime health probe (`/api/v1/health`), and Uvicorn launch.
   - Frontend Static Site rebuild (`npm ci && npm run build`) and CDN publication with SPA rewrite rules.
