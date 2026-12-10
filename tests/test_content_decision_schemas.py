"""Tests for the content decision domain schemas (Task 1).

Verifies platform normalization/dedup, unsupported-platform rejection, and
creator-id cleaning on NewAccountBrief.
"""

from pydantic import ValidationError
import pytest

from creator_assistant.content_decision.schemas import NewAccountBrief


def test_new_account_brief_normalizes_platforms_and_creator_ids():
    brief = NewAccountBrief(
        account_name="AI效率观察",
        vertical="AI工具",
        target_audience="想提升效率的知识工作者",
        platforms=["douyin", "xiaohongshu", "douyin"],
        benchmark_creator_ids=[" a1 ", "a2", "a1"],
        content_goal="30天验证选题方向",
        persona="理性、短句、强信息密度",
        production_capacity="每天1条短视频",
    )

    assert brief.platforms == ["douyin", "xiaohongshu"]
    assert brief.benchmark_creator_ids == ["a1", "a2"]
    assert brief.exclude_commerce is True


def test_new_account_brief_rejects_unsupported_platform():
    with pytest.raises(ValidationError, match="不支持的平台"):
        NewAccountBrief(
            account_name="测试账号",
            vertical="AI工具",
            target_audience="知识工作者",
            platforms=["bilibili"],
            benchmark_creator_ids=["a1"],
            content_goal="验证选题",
            persona="专业",
            production_capacity="每周3条",
        )


def test_new_account_brief_defaults_exclude_commerce_true():
    brief = NewAccountBrief(
        account_name="账号",
        vertical="AI",
        target_audience="人",
        platforms=["douyin"],
        benchmark_creator_ids=["a1"],
        content_goal="目标",
        persona="风格",
        production_capacity="每天1条",
    )
    assert brief.exclude_commerce is True
    assert brief.platforms == ["douyin"]
