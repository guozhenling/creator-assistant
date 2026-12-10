import json
from pathlib import Path

import pytest

from creator_assistant.platforms.base import PlatformCollector
from creator_assistant.platforms.douyin import DouyinCollector


@pytest.fixture
def sample_douyin_payload() -> dict:
    fixture_path = Path(__file__).parent / "fixtures" / "douyin_creator.json"
    return json.loads(fixture_path.read_text())


def test_douyin_collector_returns_creator_record(sample_douyin_payload: dict) -> None:
    collector = DouyinCollector()
    result = collector.parse_creator_payload(sample_douyin_payload)

    assert isinstance(collector, PlatformCollector)
    assert len(result.records) == 1
    assert result.records[0].platform == collector.platform_name
    assert result.records[0].record_type == "creator"
    assert result.records[0].external_id == "douyin_123456"
    assert result.records[0].payload == sample_douyin_payload


def test_douyin_collector_collect_creator_bundle_uses_live_payload(monkeypatch) -> None:
    collector = DouyinCollector()

    monkeypatch.setattr(
        "creator_assistant.platforms.douyin.extract_creator_payload",
        lambda platform, external_id: {
            "platform": platform,
            "profile_url": f"https://www.douyin.com/user/{external_id}",
            "creator": {
                "external_id": external_id,
                "display_name": "Live Douyin Creator",
                "handle": external_id,
                "followers": 321,
            },
            "posts": [
                {
                    "external_id": f"{external_id}-post-1",
                    "title": "Live post",
                    "like_count": 99,
                }
            ],
        },
    )

    result = collector.collect_creator_bundle("douyin_live_001")

    assert len(result.records) == 1
    assert result.records[0].external_id == "douyin_live_001"
    assert result.records[0].payload["posts"][0]["external_id"] == "douyin_live_001-post-1"
