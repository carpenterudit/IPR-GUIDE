#!/bin/sh
set -e

mkdir -p "${UPLOAD_DIR:-/app/storage/uploads}" "${REPORT_DIR:-/app/storage/reports}"
alembic upgrade head
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers "${WEB_CONCURRENCY:-2}"
