from creator_assistant.config import Settings, get_default_benchmark_groups_path


def test_settings_load_from_environment(monkeypatch):
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", "postgresql://localhost/test")
    monkeypatch.setenv("RAW_ARCHIVE_DIR", "/tmp/raw")
    monkeypatch.setenv("XIAOHONGSHU_COOKIE", "cookie-value")
    monkeypatch.setenv("XIAOHONGSHU_USER_AGENT", "ua-value")
    settings = Settings()

    assert settings.app_env == "test"
    assert settings.database_url.endswith("/test")
    assert settings.raw_archive_dir == "/tmp/raw"
    assert settings.xiaohongshu_cookie == "cookie-value"
    assert settings.xiaohongshu_user_agent == "ua-value"


def test_settings_load_from_dotenv_file(tmp_path, monkeypatch):
    dotenv_path = tmp_path / ".env"
    dotenv_path.write_text(
        "APP_ENV=test\n"
        "DATABASE_URL=postgresql://localhost/dotenv\n"
        "RAW_ARCHIVE_DIR=/tmp/dotenv\n"
        "XIAOHONGSHU_COOKIE=dotenv-cookie\n"
        "XIAOHONGSHU_USER_AGENT=dotenv-ua\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("APP_ENV", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("RAW_ARCHIVE_DIR", raising=False)

    settings = Settings()

    assert settings.app_env == "test"
    assert settings.database_url.endswith("/dotenv")
    assert settings.raw_archive_dir == "/tmp/dotenv"
    assert settings.xiaohongshu_cookie == "dotenv-cookie"
    assert settings.xiaohongshu_user_agent == "dotenv-ua"


def test_get_default_benchmark_groups_path_points_to_example_file() -> None:
    path = get_default_benchmark_groups_path()

    assert path.name == "benchmark_groups.example.yaml"
    assert path.exists()


def test_settings_fall_back_to_local_defaults(monkeypatch) -> None:
    monkeypatch.delenv("APP_ENV", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("RAW_ARCHIVE_DIR", raising=False)

    settings = Settings(_env_file=None)

    assert settings.database_url == "sqlite+pysqlite:///./work/creator-assistant.db"
    assert settings.raw_archive_dir == "./work/raw"
