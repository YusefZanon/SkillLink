#!/bin/sh
set -e

echo "==> Running database migrations"
alembic upgrade head

echo "==> Bootstrapping (admin account, demo data, knowledge base index)"
python -m app.bootstrap

echo "==> Starting API"
# One worker: WebSocket connections are tracked in process memory.
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips="*"
