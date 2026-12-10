"""Tests for the content-decision workbench task + API (Task 7).

Validates the route returns 422 on an empty account_name (Pydantic validation),
accepts a valid brief with the runner's submit method monkeypatched, and that a
real submit produces a succeeded task with a written report artifact.
"""

from pathlib import Path
import time

from fastapi.testclient import TestClient

from creator_assistant.api.main import app


def _configure_env(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{tmp_path / 'cd.db'}")
    monkeypatch.setenv("RAW_ARCHIVE_DIR", str(tmp_path / "raw"))
    monkeypatch.setenv("REPORT_DIR", str(tmp_path / "reports-default"))


def _wait_for_terminal(client: TestClient, task_id: str, timeout: float = 30.0) -> dict:
    deadline = time.monotonic() + timeout
    last = None
    while time.monotonic() < deadline:
        resp = client.get(f"/workbench/tasks/{task_id}")
        assert resp.status_code == 200
        last = resp.json()
        if last["status"] in ("succeeded", "failed"):
            return last
        time.sleep(0.2)
    raise AssertionError(f"task {task_id} did not reach terminal state, last={last}")


def test_submit_content_decision_validates_required_brief_fields(monkeypatch, tmp_path: Path) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(app)

    # account_name empty → Pydantic ValidationError surfaces as 422
    response = client.post("/workbench/tasks/content-decision", json={"account_name": ""})

    assert response.status_code == 422


def test_submit_content_decision_accepts_valid_payload(monkeypatch, tmp_path: Path) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(app)

    from creator_assistant.workbench import runner as runner_module

    def fake_submit_content_decision(**kwargs):
        return {"task_id": "t1", "task_type": "content_decision", "status": "queued", "events": []}

    monkeypatch.setattr(runner_module.runner, "submit_content_decision", fake_submit_content_decision)

    response = client.post(
        "/workbench/tasks/content-decision",
        json={
            "account_name": "AI效率观察",
            "vertical": "AI工具",
            "target_audience": "知识工作者",
            "platforms": ["douyin"],
            "benchmark_creator_ids": ["c1"],
            "content_goal": "30天验证选题",
            "persona": "实用、理性",
            "production_capacity": "每天1条",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["task_type"] == "content_decision"


def test_content_decision_task_succeeds_with_report_artifact(monkeypatch, tmp_path: Path) -> None:
    """Full submit → worker → succeeded, with a content-decision-*.md report written.

    Uses the real runner (no monkeypatch) so the worker thread actually runs
    run_content_decision against the test DB. Seed a benchmark creator + content
    so evidence is non-empty and opportunities/calendar are produced.
    """
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(app)

    from datetime import UTC, datetime

    from creator_assistant.config import Settings
    from creator_assistant.db.repositories import (
        create_metric_snapshot,
        upsert_content_item,
        upsert_creator,
    )
    from creator_assistant.db.session import session_scope
    from creator_assistant.normalization import NormalizedContentItem, NormalizedCreator

    settings = Settings()
    with session_scope(settings.database_url) as session:
        upsert_creator(session, NormalizedCreator("douyin", "c1", "账号1", "https://x", None))
        upsert_content_item(
            session,
            NormalizedContentItem(
                platform="douyin",
                content_id="v1",
                creator_id="c1",
                title="AI工具让周报快10倍",
                video_details={"topic_tags": ["AI工具"]},
            ),
        )
        create_metric_snapshot(
            session,
            entity_type="content",
            entity_id="v1",
            snapshot_time=datetime(2026, 7, 2, tzinfo=UTC),
            like_count=100,
            comment_count=20,
            share_count=10,
            favorite_count=8,
            view_count=1000,
        )

    submit = client.post(
        "/workbench/tasks/content-decision",
        json={
            "account_name": "AI效率观察",
            "vertical": "AI工具",
            "target_audience": "知识工作者",
            "platforms": ["douyin"],
            "benchmark_creator_ids": ["c1"],
            "content_goal": "30天验证选题",
            "persona": "实用、理性",
            "production_capacity": "每天1条",
            "report_dir": str(tmp_path / "reports"),
        },
    )
    assert submit.status_code == 200
    task = submit.json()
    assert task["task_type"] == "content_decision"

    final = _wait_for_terminal(client, task["task_id"])
    assert final["status"] == "succeeded"
    assert final["stage"] == "completed"
    report_path = final["artifacts"]["report_path"]
    assert Path(report_path).exists()
    assert Path(report_path).name.startswith("新账号内容决策")
    # result summary carries the decision counts
    rs = final["result_summary"]
    assert rs["report_artifact"] == report_path


def test_content_decision_task_honors_report_dir(monkeypatch, tmp_path: Path) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(app)

    from datetime import UTC, datetime

    from creator_assistant.config import Settings
    from creator_assistant.db.repositories import (
        create_metric_snapshot,
        upsert_content_item,
        upsert_creator,
    )
    from creator_assistant.db.session import session_scope
    from creator_assistant.normalization import NormalizedContentItem, NormalizedCreator

    settings = Settings()
    with session_scope(settings.database_url) as session:
        upsert_creator(session, NormalizedCreator("douyin", "c9", "账号9", "https://x", None))
        upsert_content_item(
            session,
            NormalizedContentItem(
                platform="douyin",
                content_id="v9",
                creator_id="c9",
                title="AI效率拆解",
                video_details={"topic_tags": ["AI效率"]},
            ),
        )
        create_metric_snapshot(
            session,
            entity_type="content",
            entity_id="v9",
            snapshot_time=datetime(2026, 7, 2, tzinfo=UTC),
            like_count=100,
            comment_count=20,
            share_count=10,
            favorite_count=8,
            view_count=1000,
        )

    custom_report_dir = tmp_path / "custom-reports"
    submit = client.post(
        "/workbench/tasks/content-decision",
        json={
            "account_name": "AI效率观察",
            "vertical": "AI工具",
            "target_audience": "知识工作者",
            "platforms": ["douyin"],
            "benchmark_creator_ids": ["c9"],
            "content_goal": "30天验证选题",
            "persona": "实用、理性",
            "production_capacity": "每天1条",
            "report_dir": str(custom_report_dir),
        },
    )
    assert submit.status_code == 200

    final = _wait_for_terminal(client, submit.json()["task_id"])
    report_path = Path(final["artifacts"]["report_path"])

    assert report_path.exists()
    assert report_path.parent == custom_report_dir
