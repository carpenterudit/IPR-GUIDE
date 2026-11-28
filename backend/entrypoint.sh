#!/bin/sh
set -e

mkdir -p "${UPLOAD_DIR:-/app/storage/uploads}" "${REPORT_DIR:-/app/storage/reports}"
alembic upgrade head
exec uvicorn app.main:app \
    --host 0.0.0.0 \
    --port "${PORT:-8000}" \
    --workers "${WEB_CONCURRENCY:-1}" \
    --proxy-headers \
    --forwarded-allow-ips="${FORWARDED_ALLOW_IPS:-*}"
