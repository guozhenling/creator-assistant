import json
from pathlib import Path

import pytest

from creator_assistant.platforms.base import PlatformCollector
from creator_assistant.platforms.youtube import YoutubeCollector


@pytest.fixture
def sample_youtube_payload() -> dict:
    fixture_path = Path(__file__).parent / "fixtures" / "youtube_creator.json"
    return json.loads(fixture_path.read_text())


def test_youtube_collector_returns_creator_record(sample_youtube_payload: dict) -> None:
    collector = YoutubeCollector()

    result = collector.parse_creator_payload(sample_youtube_payload)

    assert isinstance(collector, PlatformCollector)
    assert collector.platform_name == "youtube"
    assert len(result.records) == 1
    assert result.records[0].platform == "youtube"
    assert result.records[0].record_type == "creator"
    assert result.records[0].external_id == "UC_youtube_123456"
    assert result.records[0].payload == sample_youtube_payload


def test_youtube_collector_collect_creator_bundle_uses_live_payload(monkeypatch) -> None:
    collector = YoutubeCollector()

    monkeypatch.setattr(
        "creator_assistant.platforms.youtube.extract_creator_payload",
        lambda platform, external_id: {
            "platform": platform,
            "profile_url": f"https://www.youtube.com/@{external_id.lstrip('@')}",
            "creator": {
                "external_id": external_id,
                "display_name": "Live YouTube Creator",
                "handle": external_id,
                "followers": 321,
            },
            "videos": [
                {
                    "external_id": f"{external_id}-video-1",
                    "title": "Live video",
                    "like_count": 99,
                    "view_count": 1000,
                }
            ],
        },
    )

    result = collector.collect_creator_bundle("@live_creator")

    assert len(result.records) == 1
    assert result.records[0].external_id == "@live_creator"
    assert result.records[0].payload["videos"][0]["external_id"] == "@live_creator-video-1"
