"""Workbench task + multimodal analysis integration tests (Task 3)."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from creator_assistant.api.main import create_app


def test_submit_multimodal_workbench_task(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{tmp_path / 'workbench.db'}")
    client = TestClient(create_app())

    response = client.post(
        "/workbench/tasks/multimodal-analysis",
        json={
            "platform": "xiaohongshu",
            "creator_id": "creator-1",
            "limit": 20,
            "strategy": "standard",
            "modalities": ["image"],
            "skip_existing": True,
            "generate_assets": True,
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["task_type"] == "multimodal_analysis"
    assert payload["task_id"]


def test_submit_multimodal_rejects_bad_platform(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{tmp_path / 'workbench-bad.db'}")
    client = TestClient(create_app())

    response = client.post(
        "/workbench/tasks/multimodal-analysis",
        json={
            "platform": "bilibili",
            "creator_id": "creator-1",
            "limit": 20,
            "modalities": ["image"],
        },
    )

    assert response.status_code == 422
