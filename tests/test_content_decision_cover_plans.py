"""Cover paradigm integration tests for content decisions (Task 9)."""

from __future__ import annotations

from datetime import UTC, datetime

from creator_assistant.content_decision.evidence import load_benchmark_evidence
from creator_assistant.content_decision.planner import build_content_decision
from creator_assistant.content_decision.reporting import render_content_decision_report
from creator_assistant.content_decision.schemas import BenchmarkEvidenceItem, NewAccountBrief
from creator_assistant.cover_semantics.schemas import CoverTemplate, VerticalCoverParadigm
from creator_assistant.db.repositories import (
    create_creator_paradigm,
    create_metric_snapshot,
    upsert_content_item,
    upsert_creator,
)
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


def _template(template_name: str = "结果对比封面") -> CoverTemplate:
    return CoverTemplate(
        template_id="tpl-result-compare",
        template_name=template_name,
        template_formula="人物半身 + 前后结果对比 + 一句收益型大字",
        best_for_topics=["AI工具", "效率提升"],
        composition_rule={"subject": "left portrait", "contrast_panel": "right before-after cards"},
        text_rule={"headline_pattern": "不用X，也能Y", "subheadline_pattern": "3步完成"},
        visual_anchor_rule={"anchor": "redrawn workflow screenshot"},
        color_lighting_rule={"palette": "clean warm office"},
        production_recipe={
            "image_prompt_template": "Original creator in a clean office with a safe text area.",
            "copywriting_templates": ["不用熬夜，也能交周报"],
            "layout_guidance": "9:16, subject left 45%, headline right 55%",
            "negative_prompt": (
                "Do not copy the face, voice, watermark, logo, exact room, exact outfit or clothing, "
                "exact cover text, or exact composition; create original assets."
            ),
            "adaptation_notes": ["Adapt the structure to the new account; do not copy source covers."],
        },
        representative_samples=[{"content_id": "v1", "metrics": {"like_count": 1000}, "note": "弱关联，不做因果判断"}],
        performance_hint={"sample_size": 1, "note": "弱关联，不做因果判断"},
    )


def _vertical_paradigm(template_name: str = "结果对比封面") -> VerticalCoverParadigm:
    return VerticalCoverParadigm(
        vertical="AI工具",
        platforms=["douyin"],
        template_library=[_template(template_name)],
        selection_guidance={"metric_caveat": "弱关联，不做因果判断"},
    )


def _seed_content(db_session) -> None:
    upsert_creator(
        db_session,
        NormalizedCreator("douyin", "c1", "账号1", "https://example.test/c1", None),
    )
    upsert_content_item(
        db_session,
        NormalizedContentItem(
            platform="douyin",
            content_id="v1",
            creator_id="c1",
            title="AI工具让周报快10倍",
            video_details={"topic_tags": ["AI工具"]},
        ),
    )
    create_metric_snapshot(
        db_session,
        entity_type="content",
        entity_id="v1",
        snapshot_time=datetime(2026, 7, 2, tzinfo=UTC),
        like_count=100,
        comment_count=20,
        share_count=10,
        favorite_count=8,
        view_count=1000,
    )


def test_build_content_decision_defaults_cover_fields_without_cover_paradigm() -> None:
    result = build_content_decision(
        _brief(),
        [
            BenchmarkEvidenceItem("douyin", "c1", "v1", "AI工具让周报快10倍", 100, 20, 10, 8, 1000, ["AI工具"], {}),
        ],
    )
    report = render_content_decision_report(result)

    assert result.cover_recommendations == []
    assert result.cover_production_plans == []
    assert "## 封面范式模板库" not in report


def test_cover_vertical_flows_from_evidence_to_planner_and_report(db_session) -> None:
    _seed_content(db_session)
    vertical = _vertical_paradigm()
    create_creator_paradigm(
        db_session,
        creator_id="vertical:ai工具",
        platform="douyin",
        paradigm_type="cover_vertical",
        paradigm_data=vertical.model_dump(mode="json"),
        generated_at=datetime(2026, 7, 3, tzinfo=UTC),
    )

    evidence = load_benchmark_evidence(db_session, _brief())
    result = build_content_decision(_brief(), evidence)
    report = render_content_decision_report(result)

    assert evidence[0].paradigm_hints["cover_vertical"]["vertical"] == "AI工具"
    assert result.cover_recommendations
    assert result.cover_production_plans
    assert "## 封面范式模板库" in report
    assert "## 单条选题封面生产方案" in report
    assert "结果对比封面" in report
    assert "不用熬夜，也能交周报" in report
    assert "弱关联参考，不做因果判断" in report
    assert "Do not copy the face" in report
    assert "exact composition" in report


def test_mixed_vertical_cover_requires_requested_platform(db_session) -> None:
    _seed_content(db_session)
    create_creator_paradigm(
        db_session,
        creator_id="vertical:ai工具",
        platform="mixed",
        paradigm_type="cover_vertical",
        paradigm_data={
            **_vertical_paradigm("小红书模板").model_dump(mode="json"),
            "platforms": ["xiaohongshu"],
        },
        generated_at=datetime(2026, 7, 4, tzinfo=UTC),
    )

    evidence = load_benchmark_evidence(db_session, _brief())

    assert "cover_vertical" not in evidence[0].paradigm_hints


def test_platform_specific_vertical_cover_wins_over_newer_mixed(db_session) -> None:
    _seed_content(db_session)
    create_creator_paradigm(
        db_session,
        creator_id="vertical:ai工具",
        platform="douyin",
        paradigm_type="cover_vertical",
        paradigm_data=_vertical_paradigm("抖音专属模板").model_dump(mode="json"),
        generated_at=datetime(2026, 7, 3, tzinfo=UTC),
    )
    create_creator_paradigm(
        db_session,
        creator_id="vertical:ai工具",
        platform="mixed",
        paradigm_type="cover_vertical",
        paradigm_data={
            **_vertical_paradigm("混合模板").model_dump(mode="json"),
            "platforms": ["douyin", "xiaohongshu"],
        },
        generated_at=datetime(2026, 7, 4, tzinfo=UTC),
    )

    evidence = load_benchmark_evidence(db_session, _brief())

    template = evidence[0].paradigm_hints["cover_vertical"]["template_library"][0]
    assert template["template_name"] == "抖音专属模板"


def test_imported_platform_specific_vertical_cover_wins_over_newer_mixed(db_session) -> None:
    _seed_content(db_session)
    create_creator_paradigm(
        db_session,
        creator_id="imported-ai-tools",
        platform="douyin",
        paradigm_type="cover_vertical",
        paradigm_data=_vertical_paradigm("导入抖音专属模板").model_dump(mode="json"),
        generated_at=datetime(2026, 7, 3, tzinfo=UTC),
    )
    create_creator_paradigm(
        db_session,
        creator_id="vertical:ai工具",
        platform="mixed",
        paradigm_type="cover_vertical",
        paradigm_data={
            **_vertical_paradigm("更新的混合模板").model_dump(mode="json"),
            "platforms": ["douyin", "xiaohongshu"],
        },
        generated_at=datetime(2026, 7, 4, tzinfo=UTC),
    )

    evidence = load_benchmark_evidence(db_session, _brief())

    template = evidence[0].paradigm_hints["cover_vertical"]["template_library"][0]
    assert template["template_name"] == "导入抖音专属模板"


def test_malformed_cover_vertical_hint_does_not_crash_planner() -> None:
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
                {"cover_vertical": {"vertical": "AI工具", "template_library": [{"broken": object()}]}},
            ),
        ],
    )

    assert result.cover_recommendations == []
    assert result.cover_production_plans == []
    assert any("封面范式" in warning for warning in result.warnings)
