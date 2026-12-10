from datetime import UTC, datetime, timedelta

from creator_assistant.cover_semantics.repositories import (
    load_cover_candidates,
    performance_label_for_metrics,
)
from creator_assistant.db.models import ContentItem, MetricSnapshot
from creator_assistant.db.session import session_scope


def test_load_cover_candidates_attaches_cover_url_and_latest_metrics(tmp_path) -> None:
    database_url = f"sqlite+pysqlite:///{tmp_path / 'db.sqlite'}"
    older = datetime.now(UTC)
    with session_scope(database_url) as session:
        session.add_all(
            [
                ContentItem(
                    platform="douyin",
                    creator_id="creator-1",
                    content_id="content-1",
                    title="标题",
                    video_details={"cover_url": "https://example.com/cover.jpg"},
                ),
                MetricSnapshot(
                    entity_type="content",
                    entity_id="content-1",
                    snapshot_time=older,
                    like_count=10,
                    comment_count=1,
                ),
                MetricSnapshot(
                    entity_type="content",
                    entity_id="content-1",
                    snapshot_time=older + timedelta(days=1),
                    like_count=100,
                    comment_count=10,
                    favorite_count=20,
                    share_count=3,
                    view_count=1000,
                ),
            ]
        )

    with session_scope(database_url) as session:
        candidates = load_cover_candidates(session, platform="douyin", creator_id="creator-1", limit=20)

    assert len(candidates) == 1
    assert candidates[0].cover_url == "https://example.com/cover.jpg"
    assert candidates[0].metrics["like_count"] == 100
    assert candidates[0].metrics["performance_label"] == "high"


def test_load_cover_candidates_uses_id_as_latest_metric_tiebreaker(tmp_path) -> None:
    database_url = f"sqlite+pysqlite:///{tmp_path / 'db.sqlite'}"
    snapshot_time = datetime(2026, 1, 1, tzinfo=UTC)
    with session_scope(database_url) as session:
        session.add(
            ContentItem(
                platform="douyin",
                creator_id="creator-1",
                content_id="content-1",
                title="标题",
                video_details={"cover": "https://example.com/cover.jpg"},
            )
        )
        session.flush()
        session.add_all(
            [
                MetricSnapshot(
                    entity_type="content",
                    entity_id="content-1",
                    snapshot_time=snapshot_time,
                    like_count=10,
                ),
                MetricSnapshot(
                    entity_type="content",
                    entity_id="content-1",
                    snapshot_time=snapshot_time,
                    like_count=20,
                ),
            ]
        )

    with session_scope(database_url) as session:
        candidates = load_cover_candidates(session, platform="douyin", creator_id="creator-1", limit=20)

    assert candidates[0].metrics["like_count"] == 20


def test_load_cover_candidates_uses_fallback_cover_keys_and_skips_missing_covers(tmp_path) -> None:
    database_url = f"sqlite+pysqlite:///{tmp_path / 'db.sqlite'}"
    with session_scope(database_url) as session:
        session.add_all(
            [
                ContentItem(
                    platform="douyin",
                    creator_id="creator-1",
                    content_id="with-cover",
                    title=None,
                    video_details={"thumbnail": "https://example.com/thumb.jpg"},
                ),
                ContentItem(
                    platform="douyin",
                    creator_id="creator-1",
                    content_id="without-cover",
                    title="跳过",
                    video_details={"video_url": "https://example.com/video.mp4"},
                ),
            ]
        )

    with session_scope(database_url) as session:
        candidates = load_cover_candidates(session, platform="douyin", creator_id="creator-1", limit=20)

    assert [candidate.content_id for candidate in candidates] == ["with-cover"]
    assert candidates[0].title == ""


def test_load_cover_candidates_labels_missing_snapshot_as_unknown(tmp_path) -> None:
    database_url = f"sqlite+pysqlite:///{tmp_path / 'db.sqlite'}"
    with session_scope(database_url) as session:
        session.add(
            ContentItem(
                platform="douyin",
                creator_id="creator-1",
                content_id="content-1",
                title="标题",
                video_details={"cover_url": "https://example.com/cover.jpg"},
            )
        )

    with session_scope(database_url) as session:
        candidates = load_cover_candidates(session, platform="douyin", creator_id="creator-1", limit=20)

    assert candidates[0].metrics["performance_label"] == "unknown"


def test_load_cover_candidates_labels_null_like_count_as_unknown(tmp_path) -> None:
    database_url = f"sqlite+pysqlite:///{tmp_path / 'db.sqlite'}"
    with session_scope(database_url) as session:
        session.add_all(
            [
                ContentItem(
                    platform="douyin",
                    creator_id="creator-1",
                    content_id="content-1",
                    title="标题",
                    video_details={"cover_url": "https://example.com/cover.jpg"},
                ),
                MetricSnapshot(
                    entity_type="content",
                    entity_id="content-1",
                    snapshot_time=datetime.now(UTC),
                    like_count=None,
                ),
            ]
        )

    with session_scope(database_url) as session:
        candidates = load_cover_candidates(session, platform="douyin", creator_id="creator-1", limit=20)

    assert candidates[0].metrics["like_count"] is None
    assert candidates[0].metrics["performance_label"] == "unknown"


def test_performance_label_for_metrics_uses_creator_relative_likes() -> None:
    assert performance_label_for_metrics({"like_count": 900}, [100, 200, 900]) == "high"
    assert performance_label_for_metrics({"like_count": 100}, [100, 200, 900]) == "low"
    assert performance_label_for_metrics({"like_count": 200}, [100, 200, 900]) == "medium"
    assert performance_label_for_metrics({}, []) == "unknown"
    assert performance_label_for_metrics({"like_count": 0}, [0, 10, 20]) == "low"
