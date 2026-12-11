import os
from pathlib import Path


def test_run_web_script_contains_local_bootstrap_defaults() -> None:
    script_path = Path(__file__).resolve().parents[1] / "run-web.sh"
    body = script_path.read_text(encoding="utf-8")

    assert "DATABASE_URL=sqlite+pysqlite:///./work/creator-assistant.db" in body
    assert "RAW_ARCHIVE_DIR=./work/raw" in body
    assert "XIAOHONGSHU_COOKIE=" in body
    assert "XIAOHONGSHU_USER_AGENT=" in body
    assert 'REPORT_DIR="${REPORT_DIR:-$ROOT_DIR/work/reports}"' in body
    assert 'PORT="${PORT:-8001}"' in body  # TaleToon takes 8000, so both apps can run side by side
    assert 'APP_URL="${APP_URL:-http://127.0.0.1:${PORT}/}"' in body
    assert 'open "$APP_URL"' in body
    assert 'uvicorn creator_assistant.api.main:app --port "$PORT" --reload --reload-dir src' in body
    assert "--reload-dir outputs" not in body


def test_run_web_script_is_executable() -> None:
    script_path = Path(__file__).resolve().parents[1] / "run-web.sh"
    assert os.access(script_path, os.X_OK), "README says ./run-web.sh; keep the executable bit"
