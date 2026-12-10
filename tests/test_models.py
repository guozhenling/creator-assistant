from creator_assistant.db.base import Base
from creator_assistant.db.models import ContentItem, Creator, SignalEvent


def test_model_tablenames_are_defined():
    assert Creator.__tablename__ == "creators"
    assert ContentItem.__tablename__ == "content_items"
    assert SignalEvent.__tablename__ == "signal_events"


def test_metadata_matches_initial_schema_tables():
    assert set(Base.metadata.tables) == {
        "benchmark_groups",
        "content_calendar_items",
        "content_decision_runs",
        "content_item_cover_features",
        "content_items",
        "content_multimodal_analyses",
        "creator_paradigms",
        "creators",
        "job_runs",
        "local_video_analysis_runs",
        "metric_snapshots",
        "model_settings",
        "signal_events",
        "topic_execution_briefs",
        "topic_opportunities",
        "topics",
        "workbench_tasks",
        "workbench_task_events",
    }


def test_scoped_model_columns_match_expected_schema():
    assert set(Creator.__table__.columns.keys()) == {
        "id",
        "platform",
        "creator_id",
        "nickname",
        "profile_url",
        "bio",
    }
    assert set(ContentItem.__table__.columns.keys()) == {
        "id",
        "platform",
        "content_id",
        "creator_id",
        "title",
        "caption",
        "video_details",
    }
    assert set(SignalEvent.__table__.columns.keys()) == {
        "id",
        "signal_type",
        "platform",
        "entity_id",
        "score",
        "reason",
        "detected_at",
        "status",
    }
