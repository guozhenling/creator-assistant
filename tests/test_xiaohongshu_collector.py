import json
from pathlib import Path

import pytest

from creator_assistant.platforms.xiaohongshu import XiaohongshuCollector


@pytest.fixture
def sample_xiaohongshu_payload() -> dict:
    fixture_path = Path(__file__).parent / "fixtures" / "xiaohongshu_creator.json"
    return json.loads(fixture_path.read_text())


def test_xiaohongshu_collector_returns_creator_record(
    sample_xiaohongshu_payload: dict,
) -> None:
    collector = XiaohongshuCollector()
    result = collector.parse_creator_payload(sample_xiaohongshu_payload)

    assert result.records[0].platform == "xiaohongshu"
    assert result.records[0].record_type == "creator"


def test_xiaohongshu_collector_preserves_creator_record_details(
    sample_xiaohongshu_payload: dict,
) -> None:
    collector = XiaohongshuCollector()
    result = collector.parse_creator_payload(sample_xiaohongshu_payload)

    assert len(result.records) == 1
    assert result.records[0].external_id == "xhs_654321"
    assert result.records[0].payload == sample_xiaohongshu_payload


def test_xiaohongshu_collector_collect_creator_bundle_uses_live_payload(monkeypatch) -> None:
    collector = XiaohongshuCollector()

    monkeypatch.setattr(
        "creator_assistant.platforms.xiaohongshu.extract_creator_payload",
        lambda platform, external_id: {
            "platform": platform,
            "creator_id": external_id,
            "profile_url": f"https://www.xiaohongshu.com/user/profile/{external_id}",
            "creator": {
                "external_id": external_id,
                "display_name": "Live XHS Creator",
                "handle": external_id,
                "followers": 654,
            },
            "notes": [
                {
                    "external_id": f"{external_id}-note-1",
                    "title": "Live note",
                    "like_count": 88,
                }
            ],
        },
    )

    result = collector.collect_creator_bundle("xhs_live_001")

    assert len(result.records) == 1
    assert result.records[0].external_id == "xhs_live_001"
    assert result.records[0].payload["notes"][0]["external_id"] == "xhs_live_001-note-1"
