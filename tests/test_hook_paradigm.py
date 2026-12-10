"""Tests for hook paradigm (rule-based title opening structure)."""

from creator_assistant.agents.paradigm.hook_paradigm import (
    HOOK_TYPES,
    analyze_hook_paradigm,
    label_hook,
)


def test_label_address_colon() -> None:
    assert label_hook("峰哥：现在顶流是峰哥小迷弟！").hook_type == "address"


def test_label_address_at_mention() -> None:
    assert label_hook("@峰哥小迷弟 出个视频").hook_type == "address"


def test_label_emotion_exclaim() -> None:
    assert label_hook("谁懂啊！韩国女家人专程来").hook_type == "emotion"


def test_label_question_mark() -> None:
    # "峰哥，女主播应该怎么追？" 带问号 → question（即便开头是称谓）
    assert label_hook("峰哥，女主播应该怎么追？").hook_type == "question"


def test_label_number_leading() -> None:
    assert label_hook("57场面试后入职OpenAI").hook_type == "number"


def test_label_statement_fallback() -> None:
    assert label_hook("刚刚 DeepSeek 开源推理神器").hook_type == "statement"


def test_label_empty_title_is_statement() -> None:
    assert label_hook("").hook_type == "statement"


def test_analyze_hook_paradigm_distribution() -> None:
    items = [
        {"title": "峰哥：现在顶流是峰哥小迷弟！", "like_count": 9357},
        {"title": "峰哥，女主播应该怎么追？", "like_count": 165},
        {"title": "谁懂啊！韩国女家人来找峰哥", "like_count": 1987},
        {"title": "57场面试后入职OpenAI", "like_count": 19},
        {"title": "刚刚 DeepSeek 开源神器", "like_count": 12},
    ]
    result = analyze_hook_paradigm(items)

    assert result["total"] == 5
    assert set(result["distribution"].keys()).issubset(set(HOOK_TYPES))
    assert result["dominant_type"] in HOOK_TYPES
    # shares sum to ~1.0
    total_share = sum(d["share"] for d in result["distribution"].values())
    assert abs(total_share - 1.0) < 0.01
    # examples captured for any present type
    for _t, exs in result["examples"].items():
        if exs:
            assert "title" in exs[0] and "opener" in exs[0]


def test_analyze_hook_paradigm_empty() -> None:
    result = analyze_hook_paradigm([])
    assert result["total"] == 0
    assert result["dominant_type"] is None
    assert "note" in result  # documents it's a title hook (v1)
