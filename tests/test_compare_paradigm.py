"""Tests for compare paradigm (cross-creator stats, no LLM)."""

from creator_assistant.agents.paradigm.compare_paradigm import (
    analyze_compare_paradigm,
    breakout_rate,
    creator_engagement_profile,
    posting_cadence,
    topic_groups,
)


def _creator(cid: str, name: str, followers: int = 10000) -> dict:
    return {"creator_id": cid, "display_name": name, "platform": "douyin", "followers": followers}


def test_creator_engagement_profile_aggregates() -> None:
    items = [
        {"title": "短", "like_count": 100, "comment_count": 10, "share_count": 5},
        {"title": "稍微长一点的标题", "like_count": 200, "comment_count": 20, "share_count": 15},
        {"title": "没有指标的", "like_count": None},
    ]
    prof = creator_engagement_profile(_creator("c1", "A"), items)
    assert prof["content_count"] == 3
    assert prof["like_median"] == 150.0  # median of [100, 200]
    assert prof["like_max"] == 200
    assert prof["comment_median"] == 15.0
    assert prof["title_len_median"] is not None


def test_breakout_rate() -> None:
    items = [{"like_count": 50}, {"like_count": 2000}, {"like_count": 5000}]
    assert breakout_rate(items, baseline=1000) == round(2 / 3, 3)


def test_breakout_rate_empty() -> None:
    assert breakout_rate([]) == 0.0


def test_posting_cadence_from_iso_times() -> None:
    items = [
        {"create_time": "2026-06-01T00:00:00Z"},
        {"create_time": "2026-06-03T00:00:00Z"},  # +2 days
        {"create_time": "2026-06-06T00:00:00Z"},  # +3 days
    ]
    cad = posting_cadence(items)
    assert cad is not None
    assert cad["median_gap_days"] == 2.5  # median of [2, 3]
    assert cad["sampled_pairs"] == 2


def test_posting_cadence_insufficient() -> None:
    assert posting_cadence([{"create_time": "2026-06-01T00:00:00Z"}]) is None


def test_topic_groups_pairs_creators() -> None:
    creators_with_items = [
        {
            "creator": {"creator_id": "c1"},
            "items": [{"topic_tags": ["AI", "教程"]}, {"topic_tags": ["AI"]}],
        },
        {
            "creator": {"creator_id": "c2"},
            "items": [{"topic_tags": ["AI"]}],
        },
    ]
    groups = topic_groups(creators_with_items)
    assert "AI" in groups
    assert set(groups["AI"]) == {"c1", "c2"}
    assert "教程" in groups  # only c1


def test_analyze_compare_paradigm_builds_peer_groups() -> None:
    creators_with_items = [
        {
            "creator": _creator("c1", "A"),
            "items": [
                {"title": "峰哥：x", "like_count": 100, "topic_tags": ["峰哥"]},
                {"title": "峰哥：y", "like_count": 5000, "topic_tags": ["峰哥"]},
            ],
        },
        {
            "creator": _creator("c2", "B"),
            "items": [
                {"title": "峰哥：z", "like_count": 300, "topic_tags": ["峰哥"]},
            ],
        },
    ]
    result = analyze_compare_paradigm(creators_with_items)
    assert result["creator_count"] == 2
    assert "峰哥" in result["peer_groups"]
    assert set(result["peer_groups"]["峰哥"]) == {"c1", "c2"}
    assert "峰哥" in result["group_stats"]
    # profiles carry breakout_rate + cadence
    for prof in result["profiles"]:
        assert "breakout_rate" in prof
        assert "cadence" in prof


def test_analyze_compare_paradigm_surfaces_per_creator_paradigms() -> None:
    creators_with_items = [{"creator": _creator("c1", "A"), "items": [{"like_count": 10}]}]
    per = {
        "c1": {
            "hook": {"dominant_type": "address", "distribution": {"address": {"share": 1.0}}},
            "cover": {"color": {"top": "#ff0000"}, "aspect_ratio": {"mean": 0.75}},
        }
    }
    result = analyze_compare_paradigm(creators_with_items, per_creator_paradigms=per)
    prof = result["profiles"][0]
    assert prof["dominant_hook"] == "address"
    assert prof["cover_color_top"] == "#ff0000"
    assert prof["cover_aspect_mean"] == 0.75
