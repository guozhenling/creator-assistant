from __future__ import annotations

from creator_assistant.content_decision.planner import build_content_decision
from creator_assistant.content_decision.schemas import (
    BenchmarkEvidenceItem,
    ExecutionBriefDraft,
    NewAccountBrief,
)
from creator_assistant.cover_semantics.decision import (
    build_pillar_cover_recommendations,
    build_topic_cover_plans,
)
from creator_assistant.cover_semantics.schemas import (
    AccountCoverParadigm,
    CoverTemplate,
    VerticalCoverParadigm,
)

SAFE_NEGATIVE_PROMPT = (
    "Do not copy the face, voice, watermark, logo, exact room, exact outfit or clothing, "
    "exact cover text, or exact composition; create original assets."
)


def _brief() -> NewAccountBrief:
    return NewAccountBrief(
        account_name="AI效率观察",
        vertical="AI工具",
        target_audience="知识工作者",
        platforms=["douyin"],
        benchmark_creator_ids=["c1"],
        content_goal="30天验证AI工具选题",
        persona="实用、理性、像资深产品经理",
        production_capacity="每天1条",
    )


def _template(name: str = "结果对比封面") -> CoverTemplate:
    return CoverTemplate(
        template_id="tpl-result-compare",
        template_name=name,
        template_formula="人物半身 + 前后结果对比 + 一句收益型大字",
        best_for_topics=["AI工具", "效率提升"],
        composition_rule={"subject": "left portrait", "contrast_panel": "right before-after cards"},
        text_rule={"headline_pattern": "不用X，也能Y", "subheadline_pattern": "3步完成"},
        visual_anchor_rule={"anchor": "workflow screenshot recreated for the new account"},
        color_lighting_rule={"palette": "clean warm office"},
        production_recipe={
            "image_prompt_template": "Original creator in a clean office with a safe text area.",
            "copywriting_templates": ["不用熬夜，也能交周报"],
            "layout_guidance": "9:16, subject left 45%, headline right 55%",
            "negative_prompt": SAFE_NEGATIVE_PROMPT,
            "adaptation_notes": ["Adapt the structure to the new account; do not copy source covers."],
        },
        representative_samples=[{"content_id": "v1", "metrics": {"like_count": 1000}, "note": "弱关联，不做因果判断"}],
        performance_hint={"sample_size": 1, "note": "弱关联，不做因果判断"},
    )


def test_pillar_cover_recommendations_return_empty_without_paradigm_or_templates() -> None:
    empty_account = AccountCoverParadigm(platform="douyin", creator_id="c1")

    assert build_pillar_cover_recommendations(["AI工具"], None) == []
    assert build_pillar_cover_recommendations(["AI工具"], empty_account) == []


def test_pillar_cover_recommendations_include_template_copywriting_and_weak_association_hint() -> None:
    vertical = VerticalCoverParadigm(
        vertical="AI工具",
        platforms=["douyin"],
        template_library=[_template()],
        selection_guidance={"metric_caveat": "弱关联，不做因果判断"},
    )

    recommendations = build_pillar_cover_recommendations(["AI工具"], vertical)

    assert len(recommendations) == 1
    assert recommendations[0].pillar == "AI工具"
    template = recommendations[0].recommended_templates[0]
    assert template["template_name"] == "结果对比封面"
    assert template["copywriting_pattern"] == "不用熬夜，也能交周报"
    assert "弱关联" in template["weak_association_hint"]
    assert "因果" in template["weak_association_hint"]


def test_pillar_cover_recommendations_accept_account_paradigm_and_limit_to_three_templates() -> None:
    account = AccountCoverParadigm(
        platform="douyin",
        creator_id="c1",
        template_library=[
            _template("模板1"),
            _template("模板2"),
            _template("模板3"),
            _template("模板4"),
        ],
    )

    recommendations = build_pillar_cover_recommendations(["AI工具"], account)

    assert len(recommendations[0].recommended_templates) == 3
    assert [item["template_name"] for item in recommendations[0].recommended_templates] == [
        "模板1",
        "模板2",
        "模板3",
    ]


def test_topic_cover_plan_uses_execution_brief_new_account_context_and_safe_negative_prompt() -> None:
    recommendations = build_pillar_cover_recommendations(
        ["AI工具"],
        VerticalCoverParadigm(
            vertical="AI工具",
            platforms=["douyin"],
            template_library=[_template()],
        ),
    )
    execution_briefs = [
        ExecutionBriefDraft(
            topic_id="topic-ai-weekly",
            opening_hook="先问：为什么周报还在手写？",
            title_options=["AI周报自动化：新账号第一条验证"],
            cover_direction="大字关键词 + 工具界面重绘",
            structure=["痛点", "方法", "示范"],
            benchmark_references=["douyin:c1:v1"],
            avoid_copying="不复刻标题、口播、镜头和封面文案。",
        )
    ]

    plans = build_topic_cover_plans(execution_briefs, recommendations, _brief())

    assert len(plans) == 1
    plan = plans[0]
    assert plan.topic_id == "topic-ai-weekly"
    assert plan.suggested_title == "AI周报自动化：新账号第一条验证"
    assert plan.selected_cover_template == "结果对比封面"
    assert plan.cover_copy["headline"]
    assert "AI效率观察" in plan.cover_copy["headline"]
    assert "AI效率观察" in plan.image_generation_prompt
    assert "AI工具" in plan.image_generation_prompt
    assert "知识工作者" in plan.image_generation_prompt
    assert "实用、理性、像资深产品经理" in plan.image_generation_prompt
    assert "original benchmark inspiration" in plan.image_generation_prompt.lower()
    assert "new account adaptation" in plan.image_generation_prompt.lower()
    assert "face" in plan.negative_prompt.lower()
    assert "voice" in plan.negative_prompt.lower()
    assert "watermark" in plan.negative_prompt.lower()
    assert "logo" in plan.negative_prompt.lower()
    assert "exact room" in plan.negative_prompt.lower()
    assert "outfit" in plan.negative_prompt.lower()
    assert "clothing" in plan.negative_prompt.lower()
    assert "exact cover text" in plan.negative_prompt.lower()
    assert "exact composition" in plan.negative_prompt.lower()


def test_topic_cover_plans_return_empty_without_recommendations() -> None:
    plans = build_topic_cover_plans(
        [
            ExecutionBriefDraft(
                topic_id="topic-ai-weekly",
                opening_hook="先问：为什么周报还在手写？",
                title_options=["AI周报自动化：新账号第一条验证"],
                cover_direction="大字关键词 + 工具界面重绘",
                structure=["痛点", "方法", "示范"],
                benchmark_references=[],
                avoid_copying="不复刻标题、口播、镜头和封面文案。",
            )
        ],
        [],
        _brief(),
    )

    assert plans == []


def test_content_decision_result_defaults_cover_fields_without_planner_changes() -> None:
    brief = _brief()
    evidence = [BenchmarkEvidenceItem("douyin", "c1", "v1", "AI工具让周报快10倍", 100, 20, 10, 8, 1000, ["AI工具"], {})]

    result = build_content_decision(brief, evidence)

    assert result.cover_recommendations == []
    assert result.cover_production_plans == []
