from pathlib import Path


def test_run_web_script_contains_local_bootstrap_defaults() -> None:
    script_path = Path(__file__).resolve().parents[1] / "run-web.sh"
    body = script_path.read_text(encoding="utf-8")

    assert "DATABASE_URL=sqlite+pysqlite:///./work/creator-assistant.db" in body
    assert "RAW_ARCHIVE_DIR=./work/raw" in body
    assert "XIAOHONGSHU_COOKIE=" in body
    assert "XIAOHONGSHU_USER_AGENT=" in body
    assert 'REPORT_DIR="${REPORT_DIR:-$ROOT_DIR/work/reports}"' in body
    assert 'APP_URL="${APP_URL:-http://127.0.0.1:8000/}"' in body
    assert 'open "$APP_URL"' in body
    assert "uvicorn creator_assistant.api.main:app --reload --reload-dir src" in body
    assert "--reload-dir outputs" not in body
