"""Tests for the LLM enhancement layer.

Covers: (1) mocked LLM rewrites positioning + execution copy (hook/titles/cover)
+ the 30-day calendar titles, (2) LLMError on the positioning call falls back
to the template, (3) malformed title_options (too few) falls back to the
template set, (4) a malformed calendar response (wrong length) falls back to
template titles, (5) enhance=True end-to-end through run_content_decision with
a mocked chat_fn persists enhanced copy, (6) a non-dict LLM payload falls back
gracefully.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from creator_assistant.config import Settings
from creator_assistant.content_decision.llm_enhancer import enhance_content_decision
from creator_assistant.content_decision.planner import build_content_decision
from creator_assistant.content_decision.schemas import BenchmarkEvidenceItem, NewAccountBrief
from creator_assistant.db.repositories import (
    create_metric_snapshot,
    upsert_content_item,
    upsert_creator,
)
from creator_assistant.db.session import session_scope
from creator_assistant.jobs.content_decision import run_content_decision
from creator_assistant.llm.client import LLMError
from creator_assistant.normalization import NormalizedContentItem, NormalizedCreator


def _brief() -> NewAccountBrief:
    return NewAccountBrief(
        account_name="AI效率观察",
        vertical="AI工具",
        target_audience="知识工作者",
        platforms=["douyin"],
        benchmark_creator_ids=["c1"],
        content_goal="30天验证AI工具选题",
        persona="实用、理性",
        production_capacity="每天1条",
    )


def _evidence() -> list[BenchmarkEvidenceItem]:
    return [
        BenchmarkEvidenceItem("douyin", "c1", "v1", "AI工具让周报快10倍", 100, 20, 10, 8, 1000, ["AI工具"], {}),
        BenchmarkEvidenceItem("douyin", "c1", "v2", "AI写作别再从空白页开始", 80, 12, 8, 5, 900, ["AI写作"], {}),
    ]


def _template_positioning(brief: NewAccountBrief) -> str:
    return (
        f"{brief.account_name} 应先围绕「{brief.vertical}」服务「{brief.target_audience}」，"
        f"用 {brief.production_capacity} 验证可重复选题。"
    )


def test_enhance_rewrites_positioning_and_execution_copy():
    brief = _brief()
    result = build_content_decision(brief, _evidence())
    template_positioning = result.positioning_summary
    assert template_positioning == _template_positioning(brief)

    calls: list[list[dict]] = []

    def fake_chat(messages, **_kwargs):
        calls.append(messages)
        user_text = messages[1]["content"]
        if "positioning_summary" in user_text and "title_options" not in user_text:
            return {"positioning_summary": "切入AI工具效率角度，与对标差异化在短句实操。"}
        if '"titles"' in user_text:
            return {"titles": [f"第{day}天·生成式标题{day}" for day in range(1, 31)]}
        return {
            "opening_hook": "先抛出周报痛点场景再切AI方案。",
            "title_options": [
                "AI工具第一周该做哪一步",
                "别急着复制爆款AI教程",
                "我用AI工具验证了30天",
            ],
            "cover_direction": "大字「周报3小时」+冲突句「别再手写」+画面：双手离开键盘",
        }

    enhanced = enhance_content_decision(result, chat_fn=fake_chat)

    assert enhanced.positioning_summary == "切入AI工具效率角度，与对标差异化在短句实操。"
    assert enhanced.positioning_summary != template_positioning
    assert enhanced.execution_briefs
    for brief_item in enhanced.execution_briefs:
        assert brief_item.opening_hook == "先抛出周报痛点场景再切AI方案。"
        assert brief_item.title_options == [
            "AI工具第一周该做哪一步",
            "别急着复制爆款AI教程",
            "我用AI工具验证了30天",
        ]
        assert brief_item.cover_direction == "大字「周报3小时」+冲突句「别再手写」+画面：双手离开键盘"
    # Calendar titles rewritten 1:1, same length, same topic_id/objective order.
    assert len(enhanced.calendar) == len(result.calendar) == 30
    for enhanced_day, original_day in zip(enhanced.calendar, result.calendar, strict=True):
        assert enhanced_day.suggested_title.startswith("第")
        assert "生成式标题" in enhanced_day.suggested_title
        assert enhanced_day.suggested_title != original_day.suggested_title
        assert enhanced_day.day == original_day.day
        assert enhanced_day.topic_id == original_day.topic_id
        assert enhanced_day.objective == original_day.objective
    # Deterministic fields untouched.
    assert enhanced.opportunities == result.opportunities
    # 1 positioning + N execution briefs + 1 calendar batched call.
    assert len(calls) == 1 + len(result.execution_briefs) + 1


def test_enhance_falls_back_to_template_on_llm_error():
    brief = _brief()
    result = build_content_decision(brief, _evidence())

    def raising_chat(_messages, **_kwargs):
        raise LLMError("boom")

    enhanced = enhance_content_decision(result, chat_fn=raising_chat)

    # Positioning + execution copy + calendar titles unchanged (template retained).
    assert enhanced.positioning_summary == _template_positioning(brief)
    assert enhanced.execution_briefs == result.execution_briefs
    assert enhanced.calendar == result.calendar


def test_enhance_falls_back_when_title_options_malformed():
    brief = _brief()
    result = build_content_decision(brief, _evidence())

    def sparse_chat(messages, **_kwargs):
        user_text = messages[1]["content"]
        if "positioning_summary" in user_text:
            return {"positioning_summary": "新的定位叙述。"}
        if '"titles"' in user_text:
            # Wrong length (only 1 title for a 30-day calendar) → keep templates.
            return {"titles": ["唯一的日历标题"]}
        # Only one title → below the 2-item threshold → keep template titles.
        return {"opening_hook": "打磨过的钩子。", "title_options": ["唯一的标题"]}

    enhanced = enhance_content_decision(result, chat_fn=sparse_chat)

    assert enhanced.positioning_summary == "新的定位叙述。"
    assert len(enhanced.execution_briefs) == len(result.execution_briefs)
    for enhanced_item, original_item in zip(enhanced.execution_briefs, result.execution_briefs, strict=True):
        assert enhanced_item.opening_hook == "打磨过的钩子。"
        # Malformed titles (<2) fall back to that brief's own template titles.
        assert enhanced_item.title_options == original_item.title_options
    # Malformed calendar response (wrong length) → template titles retained.
    assert enhanced.calendar == result.calendar


def test_enhance_falls_back_on_non_dict_payload():
    brief = _brief()
    result = build_content_decision(brief, _evidence())

    def list_payload_chat(_messages, **_kwargs):
        return ["not", "a", "dict"]

    enhanced = enhance_content_decision(result, chat_fn=list_payload_chat)

    assert enhanced.positioning_summary == _template_positioning(brief)
    assert enhanced.execution_briefs == result.execution_briefs
    assert enhanced.calendar == result.calendar


def test_enhance_rewrites_calendar_titles_in_one_batched_call():
    """A single LLM call returns 30 titles; each calendar day is rewritten 1:1,
    while topic_id / day / objective / format are preserved (deterministic truth)."""
    brief = _brief()
    result = build_content_decision(brief, _evidence())

    def titles_only_chat(messages, **_kwargs):
        user_text = messages[1]["content"]
        if '"titles"' not in user_text:
            # Skip the other calls' fields by echoing the template copy.
            if "positioning_summary" in user_text:
                return {"positioning_summary": "定位。"}
            return {
                "opening_hook": "钩子。",
                "title_options": ["t1", "t2", "t3"],
                "cover_direction": "封面。",
            }
        return {"titles": [f"打磨·第{d}天" for d in range(1, 31)]}

    enhanced = enhance_content_decision(result, chat_fn=titles_only_chat)

    assert len(enhanced.calendar) == 30
    for enhanced_day, original_day in zip(enhanced.calendar, result.calendar, strict=True):
        assert enhanced_day.suggested_title == f"打磨·第{enhanced_day.day}天"
        assert enhanced_day.topic_id == original_day.topic_id
        assert enhanced_day.objective == original_day.objective
        assert enhanced_day.format == original_day.format


def test_enhance_falls_back_when_calendar_titles_empty():
    """A response with an empty-string title would lose information — keep templates."""
    brief = _brief()
    result = build_content_decision(brief, _evidence())

    def empty_title_chat(messages, **_kwargs):
        user_text = messages[1]["content"]
        if "positioning_summary" in user_text:
            return {"positioning_summary": "定位。"}
        if '"titles"' in user_text:
            titles = [f"第{d}天" for d in range(1, 31)]
            titles[5] = ""  # one empty entry → reject the whole batch
            return {"titles": titles}
        return {"opening_hook": "钩子。", "title_options": ["t1", "t2", "t3"]}

    enhanced = enhance_content_decision(result, chat_fn=empty_title_chat)

    assert enhanced.calendar == result.calendar


@pytest.fixture()
def _seeded_db(tmp_path, monkeypatch):
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{tmp_path / 'enh.db'}")
    monkeypatch.setenv("REPORT_DIR", str(tmp_path / "reports"))
    settings = Settings()
    with session_scope(settings.database_url) as session:
        upsert_creator(session, NormalizedCreator("douyin", "c1", "账号1", "https://x", None))
        upsert_content_item(
            session,
            NormalizedContentItem(
                platform="douyin",
                content_id="v1",
                creator_id="c1",
                title="AI工具让周报快10倍",
                video_details={"topic_tags": ["AI工具"]},
            ),
        )
        create_metric_snapshot(
            session,
            entity_type="content",
            entity_id="v1",
            snapshot_time=datetime(2026, 7, 2, tzinfo=UTC),
            like_count=100,
            comment_count=20,
            share_count=10,
            favorite_count=8,
            view_count=1000,
        )
    return settings


def test_run_content_decision_with_enhance_persists_enhanced_copy(_seeded_db):
    """enhance=True wires the LLM layer into the job; mock chat_fn so no network."""
    brief = NewAccountBrief(
        account_name="AI效率观察",
        vertical="AI工具",
        target_audience="知识工作者",
        platforms=["douyin"],
        benchmark_creator_ids=["c1"],
        content_goal="30天验证选题",
        persona="实用、理性",
        production_capacity="每天1条",
    )

    def fake_chat(messages, **_kwargs):
        user_text = messages[1]["content"]
        if "positioning_summary" in user_text and "title_options" not in user_text:
            return {"positioning_summary": "生成式定位叙述：聚焦AI工具实操。"}
        return {
            "opening_hook": "生成式钩子。",
            "title_options": ["标题一", "标题二", "标题三"],
        }

    with session_scope(_seeded_db.database_url) as session:
        summary = run_content_decision(
            session,
            brief=brief,
            chat_fn=fake_chat,
            enhance=True,
        )

    assert summary["enhanced"] is True
    assert summary["positioning_summary"] == "生成式定位叙述：聚焦AI工具实操。"
    assert summary["opportunities_count"] >= 1


def test_run_content_decision_without_enhance_keeps_template(_seeded_db):
    """enhance=False (default) never calls the LLM — deterministic copy only."""
    brief = NewAccountBrief(
        account_name="AI效率观察",
        vertical="AI工具",
        target_audience="知识工作者",
        platforms=["douyin"],
        benchmark_creator_ids=["c1"],
        content_goal="30天验证选题",
        persona="实用、理性",
        production_capacity="每天1条",
    )

    def should_not_be_called(_messages, **_kwargs):
        raise AssertionError("LLM must not be called when enhance=False")

    with session_scope(_seeded_db.database_url) as session:
        summary = run_content_decision(
            session,
            brief=brief,
            chat_fn=should_not_be_called,
            enhance=False,
        )

    assert summary["enhanced"] is False
    assert summary["positioning_summary"] == _template_positioning(brief)
