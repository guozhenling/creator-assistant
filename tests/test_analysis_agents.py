from creator_assistant.agents.benchmark_gap import summarize_gap
from creator_assistant.agents.creator_growth import select_accelerating_creators
from creator_assistant.agents.topic_trend import select_rising_topics
from creator_assistant.agents.viral_content import detect_breakout_items


def test_detect_breakout_items_returns_high_score_content() -> None:
    items = [
        {"content_id": "a", "breakout_score": 0.9},
        {"content_id": "b", "breakout_score": 2.4},
    ]

    result = detect_breakout_items(items, threshold=1.5)

    assert [item["content_id"] for item in result] == ["b"]


def test_select_rising_topics_filters_by_threshold() -> None:
    topics = [
        {"topic_name": "flat", "trend_score": 0.8},
        {"topic_name": "rising", "trend_score": 1.4},
    ]

    result = select_rising_topics(topics, threshold=1.0)

    assert [topic["topic_name"] for topic in result] == ["rising"]


def test_select_accelerating_creators_filters_by_threshold() -> None:
    rows = [
        {"nickname": "A", "growth_score": 0.7},
        {"nickname": "B", "growth_score": 1.3},
    ]

    result = select_accelerating_creators(rows, threshold=1.0)

    assert [creator["nickname"] for creator in result] == ["B"]


def test_summarize_gap_returns_hit_rate_gap() -> None:
    gap = summarize_gap(
        target={"hit_rate": 0.2},
        peers=[{"hit_rate": 0.4}, {"hit_rate": 0.5}],
    )

    assert gap["hit_rate_gap"] == 0.25
