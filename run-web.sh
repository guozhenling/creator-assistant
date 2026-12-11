#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_PYTHON="$ROOT_DIR/.venv/bin/python"
ENV_FILE="$ROOT_DIR/.env"
RAW_DIR="$ROOT_DIR/work/raw"
REPORT_DIR="${REPORT_DIR:-$ROOT_DIR/work/reports}"
PORT="${PORT:-8001}"
APP_URL="${APP_URL:-http://127.0.0.1:${PORT}/}"

if [[ ! -x "$VENV_PYTHON" ]]; then
  echo "Missing virtualenv python at $VENV_PYTHON" >&2
  echo "Create the virtualenv and install dependencies first." >&2
  exit 1
fi

mkdir -p "$RAW_DIR" "$REPORT_DIR"

if [[ ! -f "$ENV_FILE" ]]; then
  cat >"$ENV_FILE" <<EOF
APP_ENV=dev
DATABASE_URL=sqlite+pysqlite:///./work/creator-assistant.db
RAW_ARCHIVE_DIR=./work/raw
LLM_API_KEY=
REPORT_DIR=./work/reports
XIAOHONGSHU_COOKIE=
XIAOHONGSHU_USER_AGENT=
EOF
  echo "Created $ENV_FILE with local SQLite defaults."
fi

cd "$ROOT_DIR"
if [[ "${1:-}" == "--reset-db" ]]; then
  "$VENV_PYTHON" -m creator_assistant.db.reset --yes
  shift
fi
echo "Starting Creator Assistant at $APP_URL"
echo "API docs: ${APP_URL}docs"

if command -v open >/dev/null 2>&1; then
  (
    sleep 2
    open "$APP_URL" >/dev/null 2>&1 || true
  ) &
fi

exec "$VENV_PYTHON" -m uvicorn creator_assistant.api.main:app --port "$PORT" --reload --reload-dir src
