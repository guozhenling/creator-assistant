from fastapi.testclient import TestClient

from creator_assistant.api.main import create_app


def _configure_env(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{tmp_path / 'db.sqlite'}")
    monkeypatch.setenv("RAW_ARCHIVE_DIR", str(tmp_path / "raw"))


def test_local_video_page_renders_upload_controls(tmp_path, monkeypatch) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(create_app())
    response = client.get("/local-video/view")
    assert response.status_code == 200
    html = response.text
    assert "本地视频拆解" in html
    assert 'type="file"' in html
    assert "/workbench/tasks/local-video-analysis" in html
    assert "fps" in html
    assert "media_resolution" in html
    assert "复制 Prompt" in html


def test_local_video_page_marks_form_as_multipart(tmp_path, monkeypatch) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(create_app())
    html = client.get("/local-video/view").text
    assert 'enctype="multipart/form-data"' in html


def test_local_video_page_nav_item_present(tmp_path, monkeypatch) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(create_app())
    html = client.get("/local-video/view").text
    assert 'aria-current="page">本地视频拆解' in html
    assert 'href="/local-video/view"' in html
