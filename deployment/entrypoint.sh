#!/bin/sh
# Updates the database, loads the Karnataka data, then starts ONE server process.
# (Live vehicles are kept in memory, so more than one process needs Redis first.)
set -e
APP_DIR="${APP_DIR:-/app}"
cd "$APP_DIR/backend"
alembic upgrade head
cd "$APP_DIR" && python -m database.seed_db
cd "$APP_DIR/backend"
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers --forwarded-allow-ips='*'
