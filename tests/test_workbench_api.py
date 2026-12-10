"""Tests for the workbench task observation API (spec §23.2, §23.3)."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
import threading
import time

from fastapi.testclient import TestClient
import pytest

from creator_assistant.api.main import app
from creator_assistant.db.models import WorkbenchTask
from creator_assistant.db.session import session_scope
from creator_assistant.db.workbench_repositories import (
    STALE_AFTER_SECONDS,
    create_workbench_task,
    get_active_workbench_task,
)
from creator_assistant.platforms.live_collect import LiveCollectError
import creator_assistant.workbench.runner as runner_mod


def _wait_for_terminal(client: TestClient, task_id: str, timeout: float = 30.0) -> dict:
    deadline = time.monotonic() + timeout
    last = None
    while time.monotonic() < deadline:
        response = client.get(f"/workbench/tasks/{task_id}")
        assert response.status_code == 200
        last = response.json()
        if last["status"] in ("succeeded", "failed"):
            return last
        time.sleep(0.2)
    raise AssertionError(f"task {task_id} did not reach terminal state, last={last}")


def _configure_env(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{tmp_path / 'workbench.db'}")
    monkeypatch.setenv("RAW_ARCHIVE_DIR", str(tmp_path / "raw"))


def test_daily_job_task_succeeds_with_ordered_events(monkeypatch, tmp_path: Path) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(app)

    submit = client.post(
        "/workbench/tasks/daily-job",
        json={
            "platforms": ["douyin"],
            "benchmark_group_ids": [1],
            "report_dir": str(tmp_path / "reports"),
        },
    )
    assert submit.status_code == 200
    task = submit.json()
    assert task["task_id"]
    assert task["task_type"] == "daily_job"
    assert task["status"] in ("queued", "running", "succeeded")

    final = _wait_for_terminal(client, task["task_id"])
    assert final["status"] == "succeeded"
    assert final["stage"] == "completed"
    assert final["artifacts"]["report_path"]
    assert Path(final["artifacts"]["report_path"]).exists()
    assert final["result_summary"]["persisted"]["creators"] >= 1

    events_response = client.get(f"/workbench/tasks/{task['task_id']}/events")
    assert events_response.status_code == 200
    stages = [event["stage"] for event in events_response.json()["events"]]
    assert stages[0] == "validating"
    assert "normalizing" in stages
    assert "analyzing" in stages
    assert "writing_report" in stages
    assert stages[-1] == "completed"
    assert events_response.json()["events"][-1]["level"] == "success"


def test_manual_collect_live_collect_error_marks_task_failed(monkeypatch, tmp_path: Path) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(app)

    import creator_assistant.platforms.live_collect as live_collect
    import creator_assistant.platforms.xiaohongshu as xiaohongshu

    def _raise_cookie_error(platform: str, external_id: str) -> dict:
        raise LiveCollectError(
            "Xiaohongshu live collection currently requires a logged-in cookie. "
            "Set XIAOHONGSHU_COOKIE and retry. This request did not fall back to fixture data."
        )

    monkeypatch.setattr(live_collect, "extract_creator_payload", _raise_cookie_error)
    monkeypatch.setattr(xiaohongshu, "extract_creator_payload", _raise_cookie_error)

    submit = client.post(
        "/workbench/tasks/manual-collect",
        json={
            "platform": "xiaohongshu",
            "creator_ids": ["5816133e6a6a695dcfabaeac"],
            "report_dir": str(tmp_path / "reports"),
        },
    )
    assert submit.status_code == 200
    task_id = submit.json()["task_id"]

    final = _wait_for_terminal(client, task_id)
    assert final["status"] == "failed"
    assert final["error_code"] == "live_collect_error"
    assert "cookie" in final["error_message"] or ".env" in final["error_message"]

    events_response = client.get(f"/workbench/tasks/{task_id}/events")
    assert events_response.json()["events"][-1]["level"] == "error"


def test_manual_collect_rejects_empty_creator_ids(monkeypatch, tmp_path: Path) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(app)
    # Start with a clean store: ensure no task from a prior test is reported as latest.
    assert client.get("/workbench/tasks/latest").json()["task"] is None

    response = client.post(
        "/workbench/tasks/manual-collect",
        json={"platform": "douyin", "creator_ids": []},
    )
    assert response.status_code == 422
    # Validation happened before submit, so still no task should have been created.
    assert client.get("/workbench/tasks/latest").json()["task"] is None


def test_manual_collect_rejects_unsupported_platform(monkeypatch, tmp_path: Path) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(app)

    response = client.post(
        "/workbench/tasks/manual-collect",
        json={"platform": "wechat", "creator_ids": ["abc"]},
    )
    assert response.status_code == 422


def test_one_active_task_guard_reattaches(monkeypatch, tmp_path: Path) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(app)
    release_worker = threading.Event()

    def blocked_daily_job(task_id: str, **_: object) -> None:
        release_worker.wait(timeout=5)
        report_path = tmp_path / "reports" / "blocked-worker.md"
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text("# blocked worker\n", encoding="utf-8")
        runner_mod.runner._record_success(task_id, {"warnings": []}, report_path)

    monkeypatch.setattr(runner_mod.runner, "_run_daily_job", blocked_daily_job)

    try:
        first = client.post(
            "/workbench/tasks/daily-job",
            json={
                "platforms": ["douyin"],
                "benchmark_group_ids": [1],
                "report_dir": str(tmp_path / "reports"),
            },
        ).json()
        second = client.post(
            "/workbench/tasks/daily-job",
            json={
                "platforms": ["douyin"],
                "benchmark_group_ids": [1],
                "report_dir": str(tmp_path / "reports"),
            },
        ).json()
        # While the first task is still active, the second submit reattaches to it.
        assert second["task_id"] == first["task_id"]
    finally:
        release_worker.set()
    _wait_for_terminal(client, first["task_id"])


def test_stale_running_task_does_not_block_new_submissions(monkeypatch, tmp_path: Path) -> None:
    _configure_env(monkeypatch, tmp_path)
    database_url = f"sqlite+pysqlite:///{tmp_path / 'workbench.db'}"
    with session_scope(database_url) as session:
        stale = create_workbench_task(
            session,
            task_id="stale-task",
            task_type="multimodal_analysis",
            input_payload={},
            input_summary={},
        )
        stale.status = "running"
        stale.updated_at = datetime.now(UTC) - timedelta(seconds=STALE_AFTER_SECONDS + 10)
        session.flush()

    with session_scope(database_url) as session:
        assert get_active_workbench_task(session) is None


def test_task_query_persists_failure_for_orphaned_running_task(monkeypatch, tmp_path: Path) -> None:
    _configure_env(monkeypatch, tmp_path)
    database_url = f"sqlite+pysqlite:///{tmp_path / 'workbench.db'}"
    with session_scope(database_url) as session:
        stale = create_workbench_task(
            session,
            task_id="orphaned-task",
            task_type="daily_job",
            input_payload={"project_id": "project"},
            input_summary={"project_id": "project"},
        )
        stale.status = "running"
        stale.stage = "planning_segments"
        stale.updated_at = datetime.now(UTC) - timedelta(seconds=STALE_AFTER_SECONDS + 10)
        session.flush()

    client = TestClient(app)
    response = client.get("/workbench/tasks/orphaned-task")

    assert response.status_code == 200
    task = response.json()
    assert task["status"] == "failed"
    assert task["persisted_status"] == "failed"
    assert task["error_code"] == "task_stale"
    assert "没有进度更新" in task["error_message"]

    with session_scope(database_url) as session:
        row = session.query(WorkbenchTask).filter_by(task_id="orphaned-task").one()
        assert row.status == "failed"
        assert row.finished_at is not None


def test_latest_task_endpoint_returns_most_recent(monkeypatch, tmp_path: Path) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(app)

    assert client.get("/workbench/tasks/latest").json()["task"] is None

    submit = client.post(
        "/workbench/tasks/daily-job",
        json={
            "platforms": ["douyin"],
            "benchmark_group_ids": [1],
            "report_dir": str(tmp_path / "reports"),
        },
    ).json()
    _wait_for_terminal(client, submit["task_id"])

    latest = client.get("/workbench/tasks/latest").json()["task"]
    assert latest["task_id"] == submit["task_id"]


def test_events_after_event_id_filter(monkeypatch, tmp_path: Path) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(app)

    submit = client.post(
        "/workbench/tasks/daily-job",
        json={
            "platforms": ["douyin"],
            "benchmark_group_ids": [1],
            "report_dir": str(tmp_path / "reports"),
        },
    ).json()
    _wait_for_terminal(client, submit["task_id"])

    all_events = client.get(f"/workbench/tasks/{submit['task_id']}/events").json()["events"]
    midpoint = all_events[len(all_events) // 2]["event_id"]
    filtered = client.get(f"/workbench/tasks/{submit['task_id']}/events?after_event_id={midpoint}").json()["events"]
    assert filtered
    assert all(event["event_id"] > midpoint for event in filtered)


def test_unknown_task_returns_404(monkeypatch, tmp_path: Path) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(app)
    assert client.get("/workbench/tasks/does-not-exist").status_code == 404
    assert client.get("/workbench/tasks/does-not-exist/events").status_code == 404


@pytest.fixture(autouse=True)
def _reset_runner():
    """Each test gets a fresh module-level runner so no state leaks across tests."""
    from creator_assistant.workbench import runner as runner_mod

    saved = runner_mod.runner
    fresh = runner_mod.WorkbenchTaskRunner()
    runner_mod.runner = fresh
    from creator_assistant.api import workbench_routes

    workbench_routes.runner = fresh
    yield
    runner_mod.runner = saved
    workbench_routes.runner = saved
