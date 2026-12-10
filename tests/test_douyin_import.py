"""Tests for Douyin JSON import (spec §10).

Covers payload validation, metric persistence, Layer B storage, upsert/idempotency,
and the full import path through Orchestrator.run_fixture_preview.
"""

import json
from pathlib import Path

import pytest

from creator_assistant.db.models import ContentItem, MetricSnapshot
from creator_assistant.db.session import session_scope
from creator_assistant.importers.json_import import load_payloads_by_platform, validate_douyin_payload
from creator_assistant.jobs.import_json import main


def _configure_env(monkeypatch, tmp_path: Path) -> str:
    db = f"sqlite+pysqlite:///{tmp_path / 'douyin-import.db'}"
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", db)
    monkeypatch.setenv("RAW_ARCHIVE_DIR", str(tmp_path / "raw"))
    return db


def _minimal_payload() -> dict:
    return {
        "douyin": [
            {
                "platform": "douyin",
                "creator": {
                    "external_id": "sec_uid_minimal",
                    "display_name": "街食实验室",
                    "followers": 128400,
                },
                "posts": [
                    {
                        "external_id": "aweme_minimal_1",
                        "title": "夜市烤串",
                        "like_count": 3421,
                    }
                ],
            }
        ]
    }


def _full_payload() -> dict:
    return {
        "douyin": [
            {
                "platform": "douyin",
                "creator": {
                    "external_id": "sec_uid_full",
                    "display_name": "街食实验室",
                    "followers": 128400,
                    "following_count": 56,
                    "aweme_count": 342,
                    "signature": "专注街头美食",
                },
                "posts": [
                    {
                        "external_id": "aweme_full_1",
                        "title": "夜市烤串",
                        "like_count": 3421,
                        "comment_count": 128,
                        "share_count": 56,
                        "collect_count": 230,
                        "play_count": 89000,
                        "duration": 38,
                        "create_time": "2026-06-28T10:00:00Z",
                    }
                ],
            }
        ]
    }


# ----------------------------------------------------------------- validation


def test_validate_rejects_missing_creator_external_id() -> None:
    with pytest.raises(ValueError, match="creator.external_id"):
        validate_douyin_payload({"platform": "douyin", "creator": {"display_name": "x"}, "posts": []})


def test_validate_rejects_missing_creator_display_name() -> None:
    with pytest.raises(ValueError, match="creator.display_name"):
        validate_douyin_payload({"platform": "douyin", "creator": {"external_id": "x"}, "posts": []})


def test_validate_rejects_post_without_external_id() -> None:
    with pytest.raises(ValueError, match="external_id"):
        validate_douyin_payload(
            {"platform": "douyin", "creator": {"external_id": "x", "display_name": "y"}, "posts": [{"title": "t"}]}
        )


def test_validate_coerces_string_typed_numbers() -> None:
    payload = {
        "platform": "douyin",
        "creator": {"external_id": "x", "display_name": "y", "followers": "12.8万"},
        "posts": [{"external_id": "a", "title": "t", "like_count": "3421", "play_count": "8.9万"}],
    }
    validate_douyin_payload(payload)
    assert payload["creator"]["followers"] == 128000
    assert payload["posts"][0]["like_count"] == 3421
    assert payload["posts"][0]["play_count"] == 89000


def test_load_payloads_validates_douyin_only(monkeypatch, tmp_path: Path) -> None:
    # xiaohongshu payload should NOT be douyin-validated (no coercion error even with string counts)
    path = tmp_path / "xhs.json"
    path.write_text(
        json.dumps({"xiaohongshu": [{"platform": "xiaohongshu", "creator_id": "x", "notes": []}]}), encoding="utf-8"
    )
    grouped = load_payloads_by_platform(path)
    assert "xiaohongshu" in grouped


# ----------------------------------------------------------------- import flow


def test_minimal_import_persists_creator_content_and_metrics(monkeypatch, tmp_path: Path) -> None:
    db = _configure_env(monkeypatch, tmp_path)
    import_path = tmp_path / "minimal.json"
    import_path.write_text(json.dumps(_minimal_payload()), encoding="utf-8")

    summary = main(import_path=import_path, report_dir=tmp_path / "reports")

    assert summary["persisted"]["creators"] == 1
    assert summary["persisted"]["content_items"] == 1
    assert summary["persisted"]["signal_events"] >= 1
    # 1 creator follower snapshot + 1 content engagement snapshot
    assert summary["persisted"]["metric_snapshots"] == 2
    assert Path(summary["report_artifact"]).exists()

    with session_scope(db) as session:
        metrics = session.query(MetricSnapshot).all()
        assert len(metrics) == 2
        creator_metric = next(m for m in metrics if m.entity_type == "creator")
        assert creator_metric.follower_count == 128400
        content_metric = next(m for m in metrics if m.entity_type == "content")
        assert content_metric.like_count == 3421


def test_full_import_persists_all_metric_fields(monkeypatch, tmp_path: Path) -> None:
    db = _configure_env(monkeypatch, tmp_path)
    import_path = tmp_path / "full.json"
    import_path.write_text(json.dumps(_full_payload()), encoding="utf-8")

    summary = main(import_path=import_path, report_dir=tmp_path / "reports")
    assert summary["persisted"]["metric_snapshots"] == 2

    with session_scope(db) as session:
        content_metric = next(m for m in session.query(MetricSnapshot).all() if m.entity_type == "content")
        assert content_metric.like_count == 3421
        assert content_metric.comment_count == 128
        assert content_metric.share_count == 56
        assert content_metric.favorite_count == 230  # collect_count
        assert content_metric.view_count == 89000  # play_count


def test_layer_b_payload_stores_video_details(monkeypatch, tmp_path: Path) -> None:
    db = _configure_env(monkeypatch, tmp_path)
    payload = {
        "douyin": [
            {
                "platform": "douyin",
                "creator": {"external_id": "sec_uid_layerb", "display_name": "x", "followers": 100},
                "posts": [
                    {
                        "external_id": "aweme_layerb_1",
                        "title": "has video",
                        "like_count": 10,
                        "video_url": "https://v.douyin.com/x.mp4",
                        "scenes": [{"index": 0, "start": 0}],
                        "speech_text": "transcript",
                    }
                ],
            }
        ]
    }
    import_path = tmp_path / "layerb.json"
    import_path.write_text(json.dumps(payload), encoding="utf-8")

    main(import_path=import_path, report_dir=tmp_path / "reports")

    with session_scope(db) as session:
        item = session.query(ContentItem).filter_by(content_id="aweme_layerb_1").one()
        assert item.video_details is not None
        assert item.video_details["video_url"] == "https://v.douyin.com/x.mp4"
        assert item.video_details["scenes"] == [{"index": 0, "start": 0}]


def test_subsequent_import_upserts_content_creates_new_metric_snapshots(monkeypatch, tmp_path: Path) -> None:
    db = _configure_env(monkeypatch, tmp_path)
    import_path = tmp_path / "minimal.json"
    import_path.write_text(json.dumps(_minimal_payload()), encoding="utf-8")

    main(import_path=import_path, report_dir=tmp_path / "reports")
    # Second import of the same creator/posts
    summary2 = main(import_path=import_path, report_dir=tmp_path / "reports")

    with session_scope(db) as session:
        # ContentItem upserted, not duplicated
        assert session.query(ContentItem).filter_by(content_id="aweme_minimal_1").count() == 1
        # Metric snapshots are time-series — second import adds fresh rows
        content_metrics = [m for m in session.query(MetricSnapshot).all() if m.entity_type == "content"]
        assert len(content_metrics) == 2

    # Both imports report persisted content_items=1 (upsert counts each call)
    assert summary2["persisted"]["content_items"] == 1
    assert summary2["persisted"]["metric_snapshots"] == 2


def test_empty_posts_imports_creator_only(monkeypatch, tmp_path: Path) -> None:
    db = _configure_env(monkeypatch, tmp_path)
    payload = {
        "douyin": [
            {
                "platform": "douyin",
                "creator": {"external_id": "sec_uid_empty", "display_name": "x", "followers": 50},
                "posts": [],
            }
        ]
    }
    import_path = tmp_path / "empty.json"
    import_path.write_text(json.dumps(payload), encoding="utf-8")

    summary = main(import_path=import_path, report_dir=tmp_path / "reports")

    assert summary["persisted"]["creators"] == 1
    assert summary["persisted"]["content_items"] == 0
    # Only the creator follower snapshot, no content snapshots
    assert summary["persisted"]["metric_snapshots"] == 1

    with session_scope(db) as session:
        assert session.query(MetricSnapshot).count() == 1


def test_import_without_metrics_creates_no_snapshots(monkeypatch, tmp_path: Path) -> None:
    """A post with no metric fields and a creator without followers writes zero snapshots."""
    db = _configure_env(monkeypatch, tmp_path)
    payload = {
        "douyin": [
            {
                "platform": "douyin",
                "creator": {"external_id": "sec_uid_nometa", "display_name": "x"},
                "posts": [{"external_id": "aweme_nometa_1", "title": "t"}],
            }
        ]
    }
    import_path = tmp_path / "nometa.json"
    import_path.write_text(json.dumps(payload), encoding="utf-8")

    summary = main(import_path=import_path, report_dir=tmp_path / "reports")

    assert summary["persisted"]["metric_snapshots"] == 0
    with session_scope(db) as session:
        assert session.query(MetricSnapshot).count() == 0
