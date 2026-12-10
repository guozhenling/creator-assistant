from fastapi.testclient import TestClient

from creator_assistant.api.main import create_app


def _configure_env(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{tmp_path / 'db.sqlite'}")
    monkeypatch.setenv("RAW_ARCHIVE_DIR", str(tmp_path / "raw"))


def test_submit_local_video_rejects_missing_file(tmp_path, monkeypatch) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(create_app())
    response = client.post("/workbench/tasks/local-video-analysis", data={"analysis_mode": "full"})
    assert response.status_code == 422


def test_submit_local_video_rejects_unsupported_file(tmp_path, monkeypatch) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(create_app())
    response = client.post(
        "/workbench/tasks/local-video-analysis",
        files={"video_file": ("clip.gif", b"gif", "image/gif")},
        data={"analysis_mode": "full", "fps": "2", "media_resolution": "default"},
    )
    assert response.status_code == 400
    assert "不支持的视频格式" in response.json()["detail"]


def test_local_video_history_starts_empty(tmp_path, monkeypatch) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(create_app())
    response = client.get("/local-video/analyses")
    assert response.status_code == 200
    assert response.json() == {"runs": []}


def test_submit_local_video_rejects_invalid_analysis_mode(tmp_path, monkeypatch) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(create_app())
    response = client.post(
        "/workbench/tasks/local-video-analysis",
        files={"video_file": ("clip.mp4", b"mp4", "video/mp4")},
        data={"analysis_mode": "bogus", "fps": "2", "media_resolution": "default"},
    )
    assert response.status_code == 400
    assert "analysis_mode" in response.json()["detail"]


def test_submit_local_video_rejects_invalid_fps(tmp_path, monkeypatch) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(create_app())
    response = client.post(
        "/workbench/tasks/local-video-analysis",
        files={"video_file": ("clip.mp4", b"mp4", "video/mp4")},
        data={"analysis_mode": "full", "fps": "99", "media_resolution": "default"},
    )
    assert response.status_code == 400
    assert "fps" in response.json()["detail"]


def test_get_local_video_analysis_404_for_missing(tmp_path, monkeypatch) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(create_app())
    response = client.get("/local-video/analyses/missing-run-id")
    assert response.status_code == 404
