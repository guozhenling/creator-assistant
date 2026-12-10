"""Tests for the content decision Markdown report renderer (Task 5)."""

from creator_assistant.content_decision.planner import build_content_decision
from creator_assistant.content_decision.reporting import render_content_decision_report
from creator_assistant.content_decision.schemas import BenchmarkEvidenceItem, NewAccountBrief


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


def test_render_content_decision_report_contains_required_sections():
    result = build_content_decision(
        _brief(),
        [
            BenchmarkEvidenceItem("douyin", "c1", "v1", "AI工具让周报快10倍", 100, 20, 10, 8, 1000, ["AI工具"], {}),
        ],
    )

    report = render_content_decision_report(result)

    assert "# 新账号内容决策报告" in report
    assert "## 账号定位" in report
    assert "## 选题机会池" in report
    assert "## 30天内容日历" in report
    assert "## 单条内容执行卡" in report
    # Commerce terms are penalized in scoring but must not appear as recommendations.
    assert "带货" not in report


def test_render_content_decision_report_includes_score_and_evidence():
    result = build_content_decision(
        _brief(),
        [
            BenchmarkEvidenceItem("douyin", "c1", "v1", "AI工具让周报快10倍", 100, 20, 10, 8, 1000, ["AI工具"], {}),
        ],
    )

    report = render_content_decision_report(result)

    # opportunity section surfaces score + evidence id
    assert "AI工具" in report
    assert "v1" in report
    # calendar lists all 30 days
    assert "Day 1:" in report
    assert "Day 30:" in report


def test_render_content_decision_report_shows_warnings_when_empty():
    result = build_content_decision(_brief(), [])
    report = render_content_decision_report(result)
    assert "## 风险与缺口" in report
    assert "没有找到可用的对标内容" in report


def test_render_content_decision_report_includes_multimodal_sections():
    """When evidence carries multimodal data, the report surfaces the two new sections."""
    result = build_content_decision(
        _brief(),
        [
            BenchmarkEvidenceItem(
                "douyin",
                "c1",
                "v1",
                "AI工具让周报快10倍",
                100,
                20,
                10,
                8,
                1000,
                ["AI工具"],
                {},
                multimodal_evidence={
                    "cover_style": {"composition": "大字封面"},
                    "video_structure": {"opening_3s": "先抛痛点"},
                    "audio_style": {"tempo": "fast"},
                    "generation_assets": {
                        "shot_storyboard": [
                            {
                                "time_range": "0-3s",
                                "visual_prompt": "Vertical talking-head shot with bold Chinese hook text",
                                "camera_prompt": "Static camera with subtle push-in",
                                "action_prompt": "Presenter states the pain point directly",
                            }
                        ],
                        "character_prompt": "A sincere workplace-growth presenter, clean urban style, not based on a real person.",
                        "bgm_prompt": "Light lofi pop beat, 95-110 BPM, optimistic but restrained.",
                        "voice_prompt": "Warm Mandarin narration, medium-fast pace, explanatory and empathetic.",
                        "cover_prompt": "Minimal vertical cover with large Chinese question text and warm beige background.",
                        "video_generation_prompt": "Create a 45-second vertical workplace-growth short video with a pain-point hook.",
                        "negative_prompt": "No copied face, voice, watermark, logo, exact room, exact outfit, or exact copyrighted shot sequence.",
                        "adaptation_notes": ["Keep the structure, replace examples with the new account's niche."],
                    },
                },
            ),
        ],
    )

    report = render_content_decision_report(result)

    assert "## 多模态对标洞察" in report
    assert "## 视频生成资产包" in report
    assert "大字封面" in report
    assert "先抛痛点" in report
    assert "视频生成资产包" in report
    # The negative prompt must be present so downstream tools know the safety boundary.
    assert "No copied face" in report
