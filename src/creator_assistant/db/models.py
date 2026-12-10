from datetime import UTC, datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from creator_assistant.db.base import Base


class Creator(Base):
    __tablename__ = "creators"

    id: Mapped[int] = mapped_column(primary_key=True)
    platform: Mapped[str] = mapped_column(String(32), index=True)
    creator_id: Mapped[str] = mapped_column(String(255), index=True)
    nickname: Mapped[str] = mapped_column(String(255))
    profile_url: Mapped[str] = mapped_column(Text)
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)


class ContentItem(Base):
    __tablename__ = "content_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    platform: Mapped[str] = mapped_column(String(32), index=True)
    content_id: Mapped[str] = mapped_column(String(255), index=True)
    creator_id: Mapped[str] = mapped_column(String(255), index=True)
    title: Mapped[str | None] = mapped_column(Text, nullable=True)
    caption: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Layer B interface: video download URL, scenes, transcript. Stored on import,
    # not processed by current signal agents. Reserved for future deep-dive analysis.
    video_details: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class MetricSnapshot(Base):
    __tablename__ = "metric_snapshots"

    id: Mapped[int] = mapped_column(primary_key=True)
    entity_type: Mapped[str] = mapped_column(String(32), index=True)
    entity_id: Mapped[str] = mapped_column(String(255), index=True)
    snapshot_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    view_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    like_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    comment_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    share_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    favorite_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    follower_count: Mapped[int | None] = mapped_column(Integer, nullable=True)


class Topic(Base):
    __tablename__ = "topics"

    id: Mapped[int] = mapped_column(primary_key=True)
    topic_id: Mapped[str] = mapped_column(String(255), index=True)
    platform: Mapped[str] = mapped_column(String(32), index=True)
    topic_name: Mapped[str] = mapped_column(String(255), index=True)
    keywords: Mapped[list[str]] = mapped_column(JSON)
    source_type: Mapped[str] = mapped_column(String(64))
    trend_score: Mapped[float] = mapped_column(Float)
    first_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class BenchmarkGroup(Base):
    __tablename__ = "benchmark_groups"

    id: Mapped[int] = mapped_column(primary_key=True)
    group_id: Mapped[str] = mapped_column(String(255), index=True)
    group_name: Mapped[str] = mapped_column(String(255))
    platform: Mapped[str] = mapped_column(String(32), index=True)
    vertical: Mapped[str] = mapped_column(String(255), index=True)
    creator_ids: Mapped[list[str]] = mapped_column(JSON)
    priority: Mapped[int] = mapped_column(Integer)
    owner: Mapped[str] = mapped_column(String(255))


class SignalEvent(Base):
    __tablename__ = "signal_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    signal_type: Mapped[str] = mapped_column(String(64), index=True)
    platform: Mapped[str] = mapped_column(String(32), index=True)
    entity_id: Mapped[str] = mapped_column(String(255), index=True)
    score: Mapped[float] = mapped_column(Float)
    reason: Mapped[dict] = mapped_column(JSON)
    detected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str | None] = mapped_column(String(64), nullable=True)


class JobRun(Base):
    __tablename__ = "job_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    job_name: Mapped[str] = mapped_column(String(255), index=True)
    job_type: Mapped[str] = mapped_column(String(64), index=True)
    status: Mapped[str] = mapped_column(String(64), index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    details: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class WorkbenchTask(Base):
    __tablename__ = "workbench_tasks"

    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    task_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    stage: Mapped[str] = mapped_column(String(32), nullable=False)
    input_payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    input_summary: Mapped[dict] = mapped_column(JSON, nullable=False)
    result_payload: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error_payload: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    progress_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    warnings: Mapped[list] = mapped_column(JSON, nullable=True)
    artifacts: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancel_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class WorkbenchTaskEvent(Base):
    __tablename__ = "workbench_task_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    level: Mapped[str] = mapped_column(String(16), nullable=False)
    stage: Mapped[str] = mapped_column(String(32), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    details: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class ContentItemCoverFeature(Base):
    """Per-content cover image features (Layer A.5: 封面范式).

    Computed locally from ContentItem's cover_url (Pillow only — no VLM).
    text_density / has_face / face_count / ocr_text are reserved for optional
    paddleocr/mediapipe enhancement and default to None until wired.
    """

    __tablename__ = "content_item_cover_features"

    id: Mapped[int] = mapped_column(primary_key=True)
    content_id: Mapped[str] = mapped_column(String(255), index=True)
    aspect_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    dominant_color: Mapped[str | None] = mapped_column(String(16), nullable=True)
    brightness: Mapped[float | None] = mapped_column(Float, nullable=True)
    saturation: Mapped[float | None] = mapped_column(Float, nullable=True)
    text_density: Mapped[float | None] = mapped_column(Float, nullable=True)
    has_face: Mapped[bool | None] = mapped_column(nullable=True)
    face_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ocr_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    analyzed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class CreatorParadigm(Base):
    """Creator-level paradigm analyses (Layer B: 标题/钩子/封面/对比范式).

    paradigm_type ∈ {"title","hook","cover","compare"}.
    paradigm_data holds the structured result for that type.
    Each run writes a fresh row (time-series, like MetricSnapshot).
    """

    __tablename__ = "creator_paradigms"

    id: Mapped[int] = mapped_column(primary_key=True)
    creator_id: Mapped[str] = mapped_column(String(255), index=True)
    platform: Mapped[str] = mapped_column(String(32), index=True)
    paradigm_type: Mapped[str] = mapped_column(String(32), index=True)
    paradigm_data: Mapped[dict] = mapped_column(JSON)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class ContentDecisionRun(Base):
    """One new-account content decision run (brief + report artifact).

    Child rows (TopicOpportunity / ContentCalendarItem / TopicExecutionBrief)
    reference run_id. Each submit creates a fresh run (time-series).
    """

    __tablename__ = "content_decision_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    account_name: Mapped[str] = mapped_column(String(255), index=True)
    vertical: Mapped[str] = mapped_column(String(255), index=True)
    platforms: Mapped[list] = mapped_column(JSON, nullable=False)
    brief: Mapped[dict] = mapped_column(JSON, nullable=False)
    report_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)


class TopicOpportunity(Base):
    """A scored topic opportunity produced by a content decision run."""

    __tablename__ = "topic_opportunities"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[str] = mapped_column(String(64), index=True)
    topic_id: Mapped[str] = mapped_column(String(64), index=True)
    topic_name: Mapped[str] = mapped_column(String(255), index=True)
    pillar: Mapped[str] = mapped_column(String(255), nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    data: Mapped[dict] = mapped_column(JSON, nullable=False)


class ContentCalendarItem(Base):
    """One day's planned post from a content decision run's 30-day calendar."""

    __tablename__ = "content_calendar_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[str] = mapped_column(String(64), index=True)
    day: Mapped[int] = mapped_column(Integer, nullable=False)
    topic_id: Mapped[str] = mapped_column(String(64), index=True)
    data: Mapped[dict] = mapped_column(JSON, nullable=False)


class TopicExecutionBrief(Base):
    """A per-topic execution brief produced by a content decision run."""

    __tablename__ = "topic_execution_briefs"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[str] = mapped_column(String(64), index=True)
    topic_id: Mapped[str] = mapped_column(String(64), index=True)
    data: Mapped[dict] = mapped_column(JSON, nullable=False)


class ModelSetting(Base):
    """Persisted model configuration (text or multimodal).

    Stores provider/base_url/model_name/enabled + capabilities/strategy JSON.
    API keys are NEVER stored here — only a ``has_api_key`` boolean. The real
    key lives in the environment / .env, so a read response can safely surface
    key-presence status without leaking the secret.
    """

    __tablename__ = "model_settings"

    id: Mapped[int] = mapped_column(primary_key=True)
    model_type: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    provider: Mapped[str] = mapped_column(String(64))
    base_url: Mapped[str] = mapped_column(String(512), default="")
    model_name: Mapped[str] = mapped_column(String(128))
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    capabilities_json: Mapped[dict] = mapped_column(JSON, default=dict)
    strategy_json: Mapped[dict] = mapped_column(JSON, default=dict)
    has_api_key: Mapped[bool] = mapped_column(Boolean, default=False)
    last_tested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_test_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    last_test_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )


class ContentMultimodalAnalysis(Base):
    """Persisted multimodal analysis for one content item (time-series).

    One row per analysis run (not upserted) so re-analysis produces fresh rows.
    Sections are stored as individual JSON columns so evidence/paradigm queries
    can read them without re-parsing the full result blob.
    """

    __tablename__ = "content_multimodal_analyses"

    id: Mapped[int] = mapped_column(primary_key=True)
    platform: Mapped[str] = mapped_column(String(32), index=True)
    creator_id: Mapped[str] = mapped_column(String(128), index=True)
    content_id: Mapped[str] = mapped_column(String(128), index=True)
    model_provider: Mapped[str] = mapped_column(String(64))
    model_name: Mapped[str] = mapped_column(String(128))
    input_modalities_json: Mapped[list] = mapped_column(JSON, default=list)
    analysis_status: Mapped[str] = mapped_column(String(32), index=True)
    cover_style_json: Mapped[dict] = mapped_column(JSON, default=dict)
    video_structure_json: Mapped[dict] = mapped_column(JSON, default=dict)
    audio_style_json: Mapped[dict] = mapped_column(JSON, default=dict)
    shot_storyboard_json: Mapped[dict] = mapped_column(JSON, default=dict)
    creative_patterns_json: Mapped[dict] = mapped_column(JSON, default=dict)
    generation_assets_json: Mapped[dict] = mapped_column(JSON, default=dict)
    raw_model_response_json: Mapped[dict] = mapped_column(JSON, default=dict)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )


class LocalVideoAnalysisRun(Base):
    """Persisted analysis for one user-uploaded local video."""

    __tablename__ = "local_video_analysis_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    source_type: Mapped[str] = mapped_column(String(32), default="local_upload")
    source_platform: Mapped[str | None] = mapped_column(String(32), nullable=True)
    source_title: Mapped[str | None] = mapped_column(String(256), nullable=True)
    source_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    tags_json: Mapped[list] = mapped_column(JSON, default=list)
    original_filename: Mapped[str] = mapped_column(String(512))
    mime_type: Mapped[str] = mapped_column(String(128))
    file_size_bytes: Mapped[int] = mapped_column(Integer)
    base64_size_bytes: Mapped[int] = mapped_column(Integer)
    local_video_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    retain_video: Mapped[bool] = mapped_column(Boolean, default=False)
    model_provider: Mapped[str] = mapped_column(String(64))
    model_name: Mapped[str] = mapped_column(String(128))
    fps: Mapped[float] = mapped_column(Float, default=2.0)
    media_resolution: Mapped[str] = mapped_column(String(32), default="default")
    analysis_mode: Mapped[str] = mapped_column(String(32), default="full")
    analysis_status: Mapped[str] = mapped_column(String(32), index=True, default="pending")
    parse_status: Mapped[str] = mapped_column(String(32), default="pending")
    summary_json: Mapped[dict] = mapped_column(JSON, default=dict)
    hook_json: Mapped[dict] = mapped_column(JSON, default=dict)
    storyboard_json: Mapped[dict] = mapped_column(JSON, default=dict)
    visual_style_json: Mapped[dict] = mapped_column(JSON, default=dict)
    audio_style_json: Mapped[dict] = mapped_column(JSON, default=dict)
    retention_json: Mapped[dict] = mapped_column(JSON, default=dict)
    creative_patterns_json: Mapped[dict] = mapped_column(JSON, default=dict)
    generation_assets_json: Mapped[dict] = mapped_column(JSON, default=dict)
    markdown_report: Mapped[str | None] = mapped_column(Text, nullable=True)
    report_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_model_response_json: Mapped[dict] = mapped_column(JSON, default=dict)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )
