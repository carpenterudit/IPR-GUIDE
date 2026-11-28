# IPR Guide — AI-Powered Intellectual Property Research Assistant

**Project Status:** **M10 Complete — Final Planned Milestone** (`M1`–`M10` implemented; **Implementation Complete — External Live Verification Pending** for host-level PostgreSQL 16, Redis 7, Docker, SMTP, and live external API keys).  
See [DEPLOYMENT_GUIDE.md](./DEPLOYMENT_GUIDE.md), [PRODUCTION_ENVIRONMENT_GUIDE.md](./PRODUCTION_ENVIRONMENT_GUIDE.md), and [M10_FINAL_COMPLETION_REPORT.md](./M10_FINAL_COMPLETION_REPORT.md) for deployment and operational instructions.

> **Disclaimer:** IPR Guide is a preliminary intellectual property research and documentation-preparation tool. It does **not** provide legal advice, guarantee patentability, or replace a qualified patent attorney or agent.

---

## 1. Project Overview

IPR Guide helps inventors, students, researchers, and startups conduct early-stage IP research by extracting technical features from invention descriptions or documents, discovering related prior art, comparing technical features, identifying documentation gaps, and generating structured preliminary research reports.

See the root planning documents for full specifications:
- `../space.md`
- `../PROJECT_PLAN.md`
- `../TECH_STACK.md`
- `../DATABASE_SCHEMA.md`
- `../API_DESIGN.md`
- `../MODULE_BREAKDOWN.md`
- `../DEVELOPMENT_ROADMAP.md`

---

## 2. Prerequisites (Windows)

- **Python 3.11+** (verified with Python 3.12)
- **Node.js 20+ (with `npm`)**
- **Docker Desktop** (recommended for running PostgreSQL 16 and Redis 7) **OR** local **PostgreSQL 16** + **Redis 7** installations

---

## 3. Starting PostgreSQL 16 & Redis 7 with Docker Compose

From `IPR-Guide/`:

```powershell
# Start PostgreSQL 16 and Redis 7 in the background
docker compose up -d

# Check container health status
docker compose ps

# View logs if needed
docker compose logs -f postgres redis
```

Optional: create an isolated PostgreSQL test database (`ipr_guide_test`) inside the running PostgreSQL container:

```powershell
docker exec -it ipr_guide_postgres psql -U ipr_user -d ipr_guide -c "CREATE DATABASE ipr_guide_test;"
```

### Local PostgreSQL / Redis Setup (Without Docker)
1. Install **PostgreSQL 16** and create database `ipr_guide` (and `ipr_guide_test`) owned by `ipr_user`.
2. Install **Redis 7** (e.g., via WSL2 or Memurai/Redis on Windows) listening on `127.0.0.1:6379`.
3. Update `backend/.env` with your local `DATABASE_URL` and `REDIS_URL`.

---

## 4. Backend Setup (Windows PowerShell)

```powershell
cd IPR-Guide\backend

# 1. Create and activate Python virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# If PowerShell blocks script activation, run:
# Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser

# 2. Install backend dependencies
python -m pip install --upgrade pip
pip install -r requirements.txt

# 3. Create environment file from template
Copy-Item .env.example .env
# Edit .env if using non-default PostgreSQL/Redis credentials
```

---

## 5. Alembic Database Migrations (PostgreSQL 16)

From `IPR-Guide\backend` with `.venv` activated and PostgreSQL running:

```powershell
# Apply all migrations (creates all 16 tables)
alembic upgrade head

# Check current migration revision
alembic current

# Verify models match database schema
alembic check
```

To generate a new migration in future modules:
```powershell
alembic revision --autogenerate -m "describe_change"
```

---

## 6. Running the Backend Server (FastAPI)

From `IPR-Guide\backend`:

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Verify endpoints in browser or PowerShell:
- Root: `http://127.0.0.1:8000/`
- Health: `http://127.0.0.1:8000/health`
- API v1 Health: `http://127.0.0.1:8000/api/v1/health`
- Swagger UI: `http://127.0.0.1:8000/docs`

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
```

---

## 7. Frontend Setup & Startup (React + Vite + Tailwind CSS)

From `IPR-Guide\frontend`:

```powershell
cd IPR-Guide\frontend

# Install Node dependencies (use npm.cmd if PowerShell blocks npm.ps1)
npm.cmd install

# Start Vite development server (http://localhost:5173)
npm.cmd run dev

# Type-check and build production bundle
npm.cmd run build
```

---

## 8. Running Tests (`pytest`)

From `IPR-Guide\backend` with `.venv` activated:

```powershell
# Run all tests (unit tests run immediately; live DB/Redis tests report SKIPPED/BLOCKED if offline)
pytest -v -rs

# Run only unit tests (no live PostgreSQL/Redis required)
pytest -v --ignore=tests/test_postgres_redis_integration.py -k "not test_postgres_connectivity_and_schema_if_available"

# Run live PostgreSQL + Redis integration tests (requires running PostgreSQL 16 + Redis 7 & migrated DB)
pytest -v tests/test_database_migrations.py tests/test_postgres_redis_integration.py -rs
```

> **Note:** Database integration tests check the real PostgreSQL server configured via `TEST_DATABASE_URL` or `DATABASE_URL` and will **not** silently fall back to SQLite. If PostgreSQL or Redis is offline, unit tests pass while live integration tests report as `SKIPPED` (`BLOCKED/NOT EXECUTED`).

---

## 9. Implemented API Endpoints (`M1`–`M8`)

### Authentication & Profile (`M2`)
- `POST /api/v1/auth/register` — Register user (Argon2id hash), issue 15-min JWT + `HttpOnly` rotating refresh cookie (per-IP rate limit)
- `POST /api/v1/auth/login` — Authenticate user, issue 15-min JWT + rotating refresh cookie (per-IP & per-account rate limits)
- `POST /api/v1/auth/refresh` — Rotate `HttpOnly` refresh cookie, detect reuse & revoke token family (per-IP rate limit)
- `POST /api/v1/auth/logout` — Revoke refresh token in PostgreSQL and clear cookie
- `GET /api/v1/auth/me` & `GET /api/v1/users/me` — Fetch current authenticated user
- `PATCH /api/v1/users/me` & `POST /api/v1/users/me/change-password` — Update profile / change password (revokes active refresh sessions)
- `POST /api/v1/auth/forgot-password` & `POST /api/v1/auth/reset-password` — Single-use hashed reset tokens (per-IP & per-account rate limits)

### Inventions & Document Processing (`M3`)
- `POST /api/v1/inventions` — Create invention (`draft` or `submitted`) with full structured validation
- `GET /api/v1/inventions` — List user's inventions (or all for admin), filterable by `status`, `q`, `include_archived`
- `GET /api/v1/inventions/{id}` — Retrieve invention detail + attached documents (owner/admin only)
- `PATCH /api/v1/inventions/{id}` — Update fields or transition `draft` ↔ `submitted` / `archived`
- `DELETE /api/v1/inventions/{id}` — Permanently delete (cascades PostgreSQL + disk files) or archive (`?archive=true`)
- `POST /api/v1/inventions/{id}/documents` — Upload `.pdf`/`.docx`/`.txt` (≤ 10 MB), verify magic bytes + SHA-256 checksum, extract text
- `GET /api/v1/inventions/{id}/documents` — List documents attached to an invention
- `GET /api/v1/documents/{id}` & `DELETE /api/v1/documents/{id}` — Retrieve metadata/extracted text or delete document

### AI / NLP Feature Extraction (`M4`)
- `POST /api/v1/inventions/{invention_id}/analyze` — Run (or reuse matching `input_hash` unless `force_rerun=true`) Gemini AI or deterministic fallback extraction
- `GET /api/v1/inventions/{invention_id}/analyses` — List analysis runs for an invention
- `GET /api/v1/analyses/{analysis_id}` — Get structured extraction, features, `is_fallback`, warnings, and legal disclaimer
- `GET /api/v1/analyses/{analysis_id}/features` — List extracted technical features with confidence scores and grounded evidence

### Prior Art Discovery & Research (`M5`)
- `POST /api/v1/inventions/{invention_id}/discover` — Generate search queries and query OpenAlex, Crossref, arXiv, and Demo Patent Corpus concurrently
- `GET /api/v1/inventions/{invention_id}/sources` — List ranked matched sources with algorithmic relevance explanations
- `GET /api/v1/inventions/{invention_id}/search-runs` — List discovery runs and per-provider execution statuses
- `GET /api/v1/sources/{source_id}` & `GET /api/v1/search-runs/{run_id}` — Inspect source metadata or search run details

### Similarity, Comparison & Gap Detection (`M6`)
- `POST /api/v1/inventions/{invention_id}/compare` — Run (or reuse unchanged `input_signature`) TF-IDF cosine + optional embedding/Gemini comparison, gap detection, and practical recommendations
- `GET /api/v1/inventions/{invention_id}/comparisons` — List persisted comparison history with `"Model / Algorithmic Similarity Estimate"` labels
- `GET /api/v1/comparisons/{comparison_id}` — Retrieve full feature-level side-by-side comparison and verified evidence references
- `GET /api/v1/inventions/{invention_id}/gaps` — List detected technical documentation gaps with severity and clarification questions
- `GET /api/v1/inventions/{invention_id}/recommendations` — List practical technical documentation/research suggestions with AI/deterministic provenance

### PDF Report Generation & Export (`M7`)
- `POST /api/v1/inventions/{invention_id}/reports` — Render and privately store a multi-page A4 ReportLab PDF dossier (Cover + Sections B–K; reuses matching `input_signature` unless `force_regenerate=true`)
- `GET /api/v1/inventions/{invention_id}/reports` — List reports for an invention (never exposes local storage paths)
- `GET /api/v1/reports/{report_id}` — Fetch report metadata, version, page count, SHA-256 checksum, and stage availability
- `GET /api/v1/reports/{report_id}/download` — Stream private PDF securely (`X-Content-Type-Options: nosniff`, `Cache-Control: private, no-store`)
- `DELETE /api/v1/reports/{report_id}` — Remove persisted report record and private stored PDF file

### Administration, Learn IPR & Support Center (`M8`)
- `GET /api/v1/admin/dashboard`, `GET /api/v1/admin/users`, `GET /api/v1/admin/users/{user_id}`, `PATCH /api/v1/admin/users/{user_id}/role`, `PATCH /api/v1/admin/users/{user_id}/status`, `GET /api/v1/admin/activity` — Admin-only (`require_admin`) real DB analytics, RBAC user management (protects self & last active admin), and audit log
- `GET /api/v1/learning/topics`, `GET /api/v1/learning/topics/{slug}`, `GET /api/v1/learning/categories`, `GET/POST /api/v1/learning/progress`, `POST/GET /api/v1/learning/bookmarks`, `DELETE /api/v1/learning/bookmarks/{topic_id}` — 12 curated Learn IPR guides referencing IP India/CGPDTM & WIPO with user-isolated progress and bookmarks
- `POST/GET /api/v1/support/tickets`, `GET /api/v1/support/tickets/{ticket_id}`, `POST /api/v1/support/tickets/{ticket_id}/messages`, `POST /api/v1/support/tickets/{ticket_id}/attachments`, `GET /api/v1/admin/support/tickets`, `PATCH/POST /api/v1/admin/support/tickets/{ticket_id}(/messages)` — Support ticketing, conversation threads, validated attachments, and admin triage

---

## 10. Troubleshooting Common Windows Errors

1. **PowerShell blocks `Activate.ps1` or `npm.ps1` (`UnauthorizedAccess`):**
   - Run `npm.cmd` instead of `npm`, or run `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser`.
2. **`psycopg.OperationalError: connection refused`:**
   - Ensure Docker Desktop and `docker compose up -d` are running, and port `5432` is reachable.
3. **`health` reports `"status": "degraded"` with `"redis": "unavailable"`:**
   - FastAPI stays online intentionally when Redis is down. Start Redis (`docker compose up -d redis`) and refresh `/api/v1/health`.
4. **`alembic upgrade head` fails with `role "ipr_user" does not exist`:**
   - Ensure `DATABASE_URL` in `backend/.env` matches the `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `POSTGRES_DB` values in `docker-compose.yml`.
