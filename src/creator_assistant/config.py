import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict
import yaml


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "dev"
    database_url: str = "sqlite+pysqlite:///./work/creator-assistant.db"
    raw_archive_dir: str = "./work/raw"
    llm_api_key: str | None = None
    llm_base_url: str = "https://api.openai.com/v1/chat/completions"
    llm_model: str = "gpt-4o-mini"
    llm_timeout_seconds: float = 300.0
    xiaohongshu_cookie: str | None = None
    xiaohongshu_user_agent: str | None = None
    # Multimodal model settings (opt-in; defaults keep the feature off so existing
    # collection/import/paradigm/content-decision flows never require configuration).
    multimodal_enabled: bool = False
    multimodal_provider: str = "mimo"
    multimodal_base_url: str = ""
    multimodal_model: str = "mimo-v2.5"
    multimodal_api_key: str | None = None
    multimodal_max_video_seconds: int = 90
    multimodal_max_frames: int = 12
    multimodal_analyze_audio: bool = True
    cover_paradigm_items_per_creator: int = 20
    cover_paradigm_template_count: int = 5
    cover_paradigm_input_strategy: str = "url_first"
    cover_paradigm_include_metrics: bool = True
    cover_paradigm_skip_existing: bool = True
    image_model_enabled: bool = False
    image_provider: str = "openai_compatible"
    image_base_url: str = "https://api.openai.com"
    image_model: str = "gpt-image-2"
    image_api_key: str | None = None
    tts_model_enabled: bool = False
    tts_provider: str = "openai_compatible"
    tts_base_url: str = "https://api.openai.com"
    tts_model: str = "gpt-4o-mini-tts"
    tts_api_key: str | None = None


def load_benchmark_groups(path: Path) -> list[dict]:
    data = yaml.safe_load(path.read_text())
    return data["groups"]


def get_default_benchmark_groups_path() -> Path:
    return Path(__file__).resolve().parents[2] / "config" / "benchmark_groups.example.yaml"


def get_default_reports_dir() -> Path:
    if report_dir := os.environ.get("REPORT_DIR"):
        return Path(report_dir).expanduser()
    return Path("work") / "reports"
