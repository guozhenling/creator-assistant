"""Tests for title paradigm (LLM-归纳). LLM call is mocked."""

from creator_assistant.agents.paradigm.title_paradigm import (
    analyze_title_paradigm,
    select_top_titles,
)


def _items(n: int = 5, base: int = 100) -> list[dict]:
    return [{"content_id": f"c{i}", "title": f"峰哥：第{i}条标题内容", "like_count": base + i} for i in range(n)]


def test_select_top_titles_returns_highest_liked() -> None:
    items = _items(10)
    top = select_top_titles(items)
    assert len(top) <= 25
    assert top[0]["like_count"] >= top[-1]["like_count"]
    assert all("title" in t for t in top)


def test_select_top_titles_handles_no_likes() -> None:
    items = [{"content_id": "c1", "title": "t"}]
    assert select_top_titles(items) == []


def test_analyze_title_paradigm_uses_mocked_llm() -> None:
    fake_paradigm = {
        "paradigms": [
            {
                "name": "称谓陈述式",
                "template": "{称谓}：{事件}",
                "frequency": "3/5",
                "why_effective": "称谓建立亲切感",
                "examples": ["峰哥：第一条"],
            }
        ],
        "overall_style": "称谓开头为主",
    }

    def fake_chat(messages, **kwargs):
        return fake_paradigm

    result = analyze_title_paradigm("测试作者", _items(6), chat_fn=fake_chat)
    assert result["creator"] == "测试作者"
    # 6 items → top 30% = 1.8, floored but min(_MIN_TITLES=3) → 3 analyzed
    assert result["total_analyzed"] == 3
    assert result["paradigms"] == fake_paradigm["paradigms"]
    assert result["overall_style"] == "称谓开头为主"
    assert not result.get("skipped", False)


def test_analyze_title_paradigm_skips_when_too_few_titles() -> None:
    items = [{"content_id": "c1", "title": "只有一条", "like_count": 100}]
    result = analyze_title_paradigm("测试作者", items, chat_fn=lambda *a, **k: {})
    assert result["skipped"] is True
    assert "不足" in result["reason"]


def test_analyze_title_paradigm_handles_llm_error() -> None:
    from creator_assistant.llm.client import LLMError

    def failing_chat(messages, **kwargs):
        raise LLMError("boom")

    result = analyze_title_paradigm("测试作者", _items(6), chat_fn=failing_chat)
    assert result["skipped"] is True
    assert "LLM 调用失败" in result["reason"]
