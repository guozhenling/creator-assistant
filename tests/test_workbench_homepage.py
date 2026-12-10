"""Structural tests for the workbench App Shell homepage.

Phase 2 (workbench-ui-redesign) replaced the single-file dashboard with an
App Shell: ``/`` is now the overview page, and the task forms live on their
own routes (accounts / analysis / decisions / tasks / model-settings). These
tests verify the shell landmarks + the shared task/copy helpers that every
page carries. Per-page structural tests live in ``tests/test_pages.py``.
"""

from pathlib import Path

from fastapi.testclient import TestClient

from creator_assistant.api.main import create_app


def _configure_env(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{tmp_path / 'home.db'}")
    monkeypatch.setenv("RAW_ARCHIVE_DIR", str(tmp_path / "raw"))


def test_workbench_homepage_renders_app_shell(monkeypatch, tmp_path: Path) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(create_app())

    response = client.get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    html = response.text
    # App Shell scaffolding.
    assert 'data-shell="workbench"' in html
    assert "data-side-nav" in html
    assert "data-task-drawer" in html
    # Primary nav.
    assert "总览" in html
    assert "账号与内容" in html
    assert "分析工作台" in html
    assert "新账号决策" in html
    assert "视频资产包" in html
    assert "报告中心" in html
    assert "模型设置" in html
    assert "任务中心" in html


def test_workbench_homepage_has_state_machine_and_polling_anchors(monkeypatch, tmp_path: Path) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(create_app())

    html = client.get("/").text

    # The state machine + poller live in the inline shared script.
    assert "POLL_INTERVAL_MS" in html
    assert "ACTIVE_STATES" in html
    assert "TERMINAL_STATES" in html
    assert "/workbench/tasks/" in html
    assert "/workbench/tasks/latest" in html


def test_workbench_homepage_locks_controls_while_running(monkeypatch, tmp_path: Path) -> None:
    """The shared script disables active task-form submit buttons during in-flight states."""
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(create_app())

    html = client.get("/").text

    assert "setControlsLocked" in html
    assert "btn.disabled" in html or ".disabled = locked" in html
    assert "applyState" in html


def test_workbench_frontend_does_not_lock_controls_for_stale_tasks(monkeypatch, tmp_path: Path) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(create_app())

    html = client.get("/").text

    assert 'const ACTIVE_STATES = new Set(["submitting", "accepted", "running"])' in html
    assert 'const ACTIVE_STATES = new Set(["submitting", "accepted", "running", "stale"])' not in html


def test_homepage_nav_links_to_task_pages(monkeypatch, tmp_path: Path) -> None:
    """The side nav links every primary destination to its route."""
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(create_app())

    html = client.get("/").text

    assert 'href="/accounts/view"' in html
    assert 'href="/analysis/view"' in html
    assert 'href="/content-decisions/view"' in html
    assert 'href="/video-assets/view"' in html
    assert 'href="/reports/view"' in html
    assert 'href="/settings/models/view"' in html
    assert 'href="/tasks/view"' in html
