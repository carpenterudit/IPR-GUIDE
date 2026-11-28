# IPR Guide — Docker & Production Deployment Guide (`M10`)

This guide documents how to run **IPR Guide** locally or in production using **Docker Compose** (recommended) or direct host processes (`FastAPI` + `React/Vite` + `PostgreSQL 16` + `Redis 7`).

---

## 1. Architecture Overview (`docker-compose.yml`)

The complete containerized stack runs 4 coordinated services on an isolated bridge network (`ipr_network`):

1. **`postgres` (`postgres:16`)**: Primary and **only** application database (`pg_isready` healthcheck, persistent `postgres_data` volume).
2. **`redis` (`redis:7-alpine`)**: Primary distributed Sliding Window Rate Limiting backend with AOF persistence (`redis-cli ping` healthcheck, `redis_data` volume). Falls back safely to PostgreSQL `auth_rate_limit_events` if Redis is unavailable.
3. **`backend` (`./backend/Dockerfile`)**: Non-root Python 3.12 container executing `entrypoint.sh`:
   - Creates `/app/storage/uploads` and `/app/storage/reports`
   - Runs `alembic upgrade head` against PostgreSQL 16 (`0001` through `0009`)
   - Starts multi-worker Uvicorn (`uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers ${WEB_CONCURRENCY:-2}`)
   - Persists private uploads and generated PDFs on `backend_storage:/app/storage`
   - Built-in container `HEALTHCHECK` calling `http://127.0.0.1:8000/health`
4. **`frontend` (`./frontend/Dockerfile`)**: Multi-stage Node 20 build (`npm ci && npm run build`) served by `nginx:1.27-alpine` with:
   - SPA `try_files $uri $uri/ /index.html;` routing
   - Reverse proxy `/api/` → `http://backend:8000/api/` preserving `X-Real-IP`, `X-Forwarded-For`, and `X-Forwarded-Proto` headers
   - `client_max_body_size 15m;` (supports 10 MB uploads cleanly)
   - `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy` headers

---

## 2. Quick Start — Full Docker Stack

From `F:\Udit Minor 1\IPR-Guide`:

```powershell
# 1. Prepare environment file from production or dev template
Copy-Item .env.production.example .env
# Edit .env to set strong POSTGRES_PASSWORD, SECRET_KEY (>= 32 random chars), CORS_ORIGINS, and optional API keys

# 2. Build images and start all 4 services in detached mode
docker compose up -d --build

# 3. Verify health status across postgres, redis, backend, and frontend
docker compose ps
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
```

- **Frontend UI (Nginx):** `http://localhost:3000` (configurable via `FRONTEND_PORT`)
- **Backend OpenAPI Docs:** `http://127.0.0.1:8000/docs`
- **Health Endpoint:** `http://127.0.0.1:8000/api/v1/health`

### Development Mode (DB & Redis Only in Docker, App on Host)

```powershell
# Start only PostgreSQL 16 and Redis 7 containers
docker compose up -d postgres redis

# Backend (Terminal 1)
cd backend
.\.venv\Scripts\Activate.ps1
alembic upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# Frontend (Terminal 2)
cd frontend
npm.cmd run dev -- --host 127.0.0.1 --port 5173
```

---

## 3. Database Migrations (`Alembic` + PostgreSQL 16)

SQLite is rejected by configuration (`DATABASE_URL` must start with `postgresql+psycopg://`, `postgresql://`, or `postgres://`). Never use `Base.metadata.create_all()` in production.

```powershell
cd backend
.\.venv\Scripts\python.exe -m alembic history
.\.venv\Scripts\python.exe -m alembic current
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m alembic heads
```

Optional test database setup for running full PostgreSQL integration tests:

```powershell
docker exec -it ipr_guide_postgres psql -U ipr_user -d ipr_guide -c "CREATE DATABASE ipr_guide_test;"
```

---

## 4. Backup & Restore Procedures

### Backup PostgreSQL 16 & Private File Storage

```powershell
# 1. Dump PostgreSQL database in compressed custom format
docker exec ipr_guide_postgres pg_dump -U ipr_user -Fc ipr_guide > ipr_guide_backup_$(Get-Date -Format 'yyyyMMdd_HHmmss').dump

# 2. Archive private storage volume (uploads & generated PDF reports)
docker run --rm -v ipr-guide_backend_storage:/data -v "${PWD}:/backup" alpine tar czf /backup/backend_storage_backup.tar.gz -C /data .
```

### Restore PostgreSQL 16 & Storage

```powershell
# 1. Restore database
Get-Content ipr_guide_backup.dump -Raw | docker exec -i ipr_guide_postgres pg_restore -U ipr_user -d ipr_guide --clean --if-exists

# 2. Restore private files
docker run --rm -v ipr-guide_backend_storage:/data -v "${PWD}:/backup" alpine sh -c "rm -rf /data/* && tar xzf /backup/backend_storage_backup.tar.gz -C /data"
```

---

## 5. Shutdown & Maintenance

```powershell
# Graceful stop preserving database, Redis AOF, and upload/report volumes
docker compose down

# Stop and delete named volumes (DESTRUCTIVE — deletes all DB rows and stored files)
docker compose down -v
```

---

## 6. Troubleshooting

1. **Docker `backend` exits during boot with `SECRET_KEY` or `DEBUG` validation error:**
   - When `APP_ENV=production`, `Settings` enforces `DEBUG=false`, `len(SECRET_KEY) >= 32`, and forbids default `change-this` placeholder strings.
2. **`/api/v1/health` returns `HTTP 503` (`"postgresql": "unavailable"`):**
   - Check `DATABASE_URL` host (`postgres` inside Docker Compose network, `127.0.0.1` on host), credentials, and `docker compose ps` health status.
3. **`/api/v1/health` returns `HTTP 200` with `"status": "degraded"` (`"redis": "unavailable"`):**
   - FastAPI stays online cleanly and automatically uses PostgreSQL `auth_rate_limit_events` for Sliding Window Rate Limiting until Redis 7 recovers.
4. **SMTP forgot-password fails silently:**
   - Check `/admin/system-logs` (`module=auth`, `level=WARNING`) — sanitized delivery failure details appear there without exposing passwords or reset tokens.
5. **Direct browser access to `/inventions` returns `HTTP 200` vs `404` under Nginx:**
   - Verify `frontend/nginx.conf` includes `try_files $uri $uri/ /index.html;` and `location /api/` proxies `/api/` to `http://backend:8000/api/`.
