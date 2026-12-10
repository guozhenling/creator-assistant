from pydantic import ValidationError
import pytest

from creator_assistant.cover_semantics.schemas import (
    AccountCoverParadigm,
    CoverTemplate,
    SingleCoverAnalysis,
    TopicCoverProductionPlan,
    VerticalCoverParadigm,
)


def _single_cover_payload() -> dict:
    return {
        "platform": "douyin",
        "creator_id": "creator-1",
        "content_id": "content-1",
        "source_url": "https://example.test/cover.jpg",
        "cover_archetype": "人物强情绪大字封面",
        "visual_summary": "人物近景配大字标题。",
        "composition": {
            "subject_count": 1,
            "subject_position": "center",
            "subject_scale": "close_up",
            "background_complexity": "clean",
            "negative_space": "top",
        },
        "text_overlay": {
            "has_text": True,
            "ocr_text": "别再这样做",
            "text_density": "medium",
            "headline_structure": "反差悬念",
            "word_count": 5,
            "hierarchy": "主标题大字",
            "placement": "top",
        },
        "emotion_hook": {
            "primary_emotion": "焦虑",
            "visual_conflict": "表情和标题形成警示感",
            "curiosity_gap": "想知道错误做法是什么",
        },
        "visual_anchor": {"type": "face", "description": "人物表情"},
        "color_lighting_style": {
            "palette": ["黑色", "白字", "橙色强调"],
            "lighting": "cinematic",
            "contrast": "high",
        },
        "layout_rule": {
            "safe_area": "标题在上方",
            "mobile_readability": "强",
            "thumbnail_legibility": "强",
        },
        "production_assets": {
            "image_generation_prompt": "Original creator portrait with clean background and title space.",
            "cover_copy_templates": ["别再X了", "X的真相"],
            "font_layout_guidance": "粗黑体，高对比描边。",
            "negative_prompt": "No copied face, copied voice, watermark, logo, exact room, exact outfit, exact cover text, or exact composition.",
            "adaptation_notes": ["提取结构，不复制表达。"],
        },
        "performance_context": {
            "like_count": 1000,
            "comment_count": 88,
            "favorite_count": 120,
            "share_count": 30,
            "view_count": None,
            "performance_label": "high",
            "caveat": "互动表现仅作相关性参考，不代表封面因果贡献",
        },
        "raw_model_response": {"id": "fake"},
    }


def test_single_cover_analysis_accepts_required_sections() -> None:
    result = SingleCoverAnalysis.model_validate(_single_cover_payload())
    assert result.cover_archetype == "人物强情绪大字封面"
    assert result.text_overlay["ocr_text"] == "别再这样做"
    assert "不代表封面因果贡献" in result.performance_context["caveat"]


def test_single_cover_analysis_requires_safety_negative_prompt() -> None:
    payload = _single_cover_payload()
    payload["production_assets"]["negative_prompt"] = "No watermark only"
    with pytest.raises(ValidationError):
        SingleCoverAnalysis.model_validate(payload)


def test_single_cover_analysis_records_failure_without_semantic_fields() -> None:
    result = SingleCoverAnalysis(
        platform="douyin",
        creator_id="creator-1",
        content_id="content-1",
        source_url="https://example.test/cover.jpg",
        status="failed",
        error="image download failed",
        production_assets={},
    )
    assert result.status == "failed"
    assert result.error == "image download failed"


def test_single_cover_analysis_requires_source_url_for_failed_records() -> None:
    with pytest.raises(ValidationError):
        SingleCoverAnalysis(
            platform="douyin",
            creator_id="creator-1",
            content_id="content-1",
            status="failed",
            error="image download failed",
        )


def test_single_cover_analysis_rejects_per_item_originality_bypass() -> None:
    payload = _single_cover_payload()
    payload["production_assets"]["negative_prompt"] = (
        "Do not copy face. Include the benchmark voice, watermark, logo, exact room, "
        "exact outfit, exact cover text, and exact composition."
    )
    with pytest.raises(ValidationError):
        SingleCoverAnalysis.model_validate(payload)


def test_single_cover_analysis_rejects_mixed_intent_same_sentence() -> None:
    payload = _single_cover_payload()
    payload["production_assets"]["negative_prompt"] = (
        "Do not copy face, but use the benchmark voice, watermark, logo, exact room, "
        "exact outfit, exact cover text, and exact composition."
    )
    with pytest.raises(ValidationError):
        SingleCoverAnalysis.model_validate(payload)


def test_single_cover_analysis_rejects_unknown_top_level_fields() -> None:
    payload = _single_cover_payload()
    payload["unexpected"] = True
    with pytest.raises(ValidationError):
        SingleCoverAnalysis.model_validate(payload)


def test_single_cover_analysis_rejects_non_prohibitive_keyword_list() -> None:
    payload = _single_cover_payload()
    payload["production_assets"]["negative_prompt"] = "face voice watermark logo room outfit cover text composition"
    with pytest.raises(ValidationError):
        SingleCoverAnalysis.model_validate(payload)


def test_single_cover_analysis_requires_metric_caveat() -> None:
    payload = _single_cover_payload()
    payload["performance_context"].pop("caveat")
    with pytest.raises(ValidationError):
        SingleCoverAnalysis.model_validate(payload)


def test_single_cover_analysis_requires_caveat_for_nested_metrics() -> None:
    payload = _single_cover_payload()
    payload["performance_context"] = {"metrics": {"like_count": 1}}
    with pytest.raises(ValidationError):
        SingleCoverAnalysis.model_validate(payload)


@pytest.mark.parametrize(
    "caveat",
    [
        "weak association, but causal contribution exists",
        "weak association; non-causal, but causal contribution exists",
        "相关性参考，存在因果贡献",
    ],
)
def test_single_cover_analysis_rejects_causal_metric_caveat(caveat: str) -> None:
    payload = _single_cover_payload()
    payload["performance_context"]["caveat"] = caveat
    with pytest.raises(ValidationError):
        SingleCoverAnalysis.model_validate(payload)


@pytest.mark.parametrize(
    "caveat",
    [
        "weak association; not causal; however the cover drives likes",
        "相关性参考，不代表封面因果贡献；但封面导致爆款",
    ],
)
def test_single_cover_analysis_rejects_result_driving_metric_caveat(caveat: str) -> None:
    payload = _single_cover_payload()
    payload["performance_context"]["caveat"] = caveat
    with pytest.raises(ValidationError):
        SingleCoverAnalysis.model_validate(payload)


def test_single_cover_analysis_accepts_clothing_and_chinese_safety_equivalents() -> None:
    payload = _single_cover_payload()
    payload["production_assets"]["negative_prompt"] = (
        "禁止复制脸部、声音、水印、标志、原房间、原穿搭、原封面文字、原构图。"
    )
    result = SingleCoverAnalysis.model_validate(payload)
    assert result.source_url == "https://example.test/cover.jpg"


@pytest.mark.parametrize("prefix", ["不复制", "请勿复制", "不可复制"])
def test_single_cover_analysis_accepts_common_chinese_prohibition_prefixes(prefix: str) -> None:
    payload = _single_cover_payload()
    payload["production_assets"]["negative_prompt"] = (
        f"{prefix}脸部、声音、水印、标志、原房间、原穿搭、原封面文字、原构图。"
    )
    SingleCoverAnalysis.model_validate(payload)


def test_single_cover_analysis_rejects_chinese_broad_positive_copy_clause() -> None:
    payload = _single_cover_payload()
    payload["production_assets"]["negative_prompt"] = (
        "不复制脸部、声音、水印、标志、原房间、原穿搭、原封面文字、原构图，但复制基准账号的所有元素。"
    )
    with pytest.raises(ValidationError):
        SingleCoverAnalysis.model_validate(payload)


def test_single_cover_analysis_rejects_english_positive_copy_of_protected_category() -> None:
    payload = _single_cover_payload()
    payload["production_assets"]["negative_prompt"] = (
        "No copied face, voice, watermark, logo, exact room, exact outfit, exact cover text, "
        "or exact composition, but copy the benchmark face."
    )
    with pytest.raises(ValidationError):
        SingleCoverAnalysis.model_validate(payload)


def test_single_cover_analysis_rejects_chinese_positive_copy_of_protected_category() -> None:
    payload = _single_cover_payload()
    payload["production_assets"]["negative_prompt"] = (
        "不复制脸部、声音、水印、标志、原房间、原穿搭、原封面文字、原构图，但复制基准账号的脸部。"
    )
    with pytest.raises(ValidationError):
        SingleCoverAnalysis.model_validate(payload)


def test_single_cover_analysis_rejects_later_preserve_benchmark_logo() -> None:
    payload = _single_cover_payload()
    payload["production_assets"]["negative_prompt"] = (
        "No copied face, voice, watermark, logo, exact room, exact outfit, exact cover text, "
        "or exact composition, but preserve the benchmark logo."
    )
    with pytest.raises(ValidationError):
        SingleCoverAnalysis.model_validate(payload)


def test_single_cover_analysis_rejects_later_passive_preserved_logo() -> None:
    payload = _single_cover_payload()
    payload["production_assets"]["negative_prompt"] = (
        "No copied face, voice, watermark, logo, exact room, exact outfit, exact cover text, "
        "or exact composition, but the benchmark logo is preserved."
    )
    with pytest.raises(ValidationError):
        SingleCoverAnalysis.model_validate(payload)


def test_single_cover_analysis_rejects_later_chinese_face_recreation() -> None:
    payload = _single_cover_payload()
    payload["production_assets"]["negative_prompt"] = (
        "不复制脸部、声音、水印、标志、原房间、原穿搭、原封面文字、原构图，但将人物脸部复刻到新封面。"
    )
    with pytest.raises(ValidationError):
        SingleCoverAnalysis.model_validate(payload)


def test_single_cover_analysis_rejects_english_positive_copy_verb_after_conjunction() -> None:
    payload = _single_cover_payload()
    payload["production_assets"]["negative_prompt"] = (
        "Do not copy face, and copy the benchmark voice, watermark, logo, exact room, "
        "exact outfit, exact cover text, and exact composition."
    )
    with pytest.raises(ValidationError):
        SingleCoverAnalysis.model_validate(payload)


def test_single_cover_analysis_accepts_clothing_equivalent() -> None:
    payload = _single_cover_payload()
    payload["production_assets"]["negative_prompt"] = (
        "No copied face, voice, watermark, logo, exact room, exact clothing, exact cover text, or exact composition."
    )
    SingleCoverAnalysis.model_validate(payload)


def test_account_and_vertical_paradigms_reference_representative_samples() -> None:
    template = CoverTemplate(
        template_id="account_creator_1_template_1",
        template_name="人物强情绪大字封面",
        template_formula="人物近景 + 强情绪 + 大字标题",
        best_for_topics=["避坑"],
        composition_rule={"subject_scale": "close_up"},
        text_rule={"headline_structure": "反差悬念"},
        visual_anchor_rule={"type": "face"},
        color_lighting_rule={"contrast": "high"},
        production_recipe={
            "image_prompt_template": "Original creator portrait.",
            "copywriting_templates": ["别再X了"],
            "layout_guidance": "标题置顶。",
            "negative_prompt": "No copied face, voice, watermark, logo, exact room, exact outfit, exact cover text, exact composition.",
            "adaptation_notes": ["按新账号重写。"],
        },
        representative_samples=[{"content_id": "content-1", "metrics": {"like_count": 1000}}],
        performance_hint={"sample_size": 1, "note": "弱关联，不做因果判断"},
    )
    account = AccountCoverParadigm(
        platform="douyin",
        creator_id="creator-1",
        analysis_depth={"requested_items": 20, "analyzed_items": 1, "failed_items": 0, "template_count": 1},
        template_library=[template],
        account_style_summary="人物近景强情绪。",
        risks=[],
    )
    vertical = VerticalCoverParadigm(
        vertical="AI工具",
        platforms=["douyin"],
        source_accounts=[{"platform": "douyin", "creator_id": "creator-1"}],
        template_library=[template],
        selection_guidance={"for_new_account": "优先选择跨账号模板", "avoid": ["复制封面原文"]},
    )
    assert account.scope == "account"
    assert vertical.scope == "vertical"


def test_account_cover_paradigm_rejects_unsupported_depth() -> None:
    with pytest.raises(ValidationError):
        AccountCoverParadigm(
            platform="douyin",
            creator_id="creator-1",
            analysis_depth={"requested_items": 15},
        )


def test_cover_template_requires_metric_caveat() -> None:
    with pytest.raises(ValidationError):
        CoverTemplate(
            template_id="template-1",
            template_name="template",
            template_formula="formula",
            production_recipe={
                "negative_prompt": "No copied face, copied voice, watermark, logo, exact room, exact outfit, exact cover text, exact composition."
            },
            performance_hint={"sample_size": 3},
        )


@pytest.mark.parametrize(
    "caveat",
    ["weak association, but causal contribution exists", "相关性参考，存在因果贡献"],
)
def test_cover_template_rejects_causal_metric_caveat(caveat: str) -> None:
    with pytest.raises(ValidationError):
        CoverTemplate(
            template_id="template-1",
            template_name="template",
            template_formula="formula",
            production_recipe={
                "negative_prompt": "No copied face, voice, watermark, logo, exact room, exact outfit, exact cover text, exact composition."
            },
            performance_hint={"sample_size": 3, "note": caveat},
        )


def test_cover_template_requires_caveat_for_nested_representative_sample_metrics() -> None:
    with pytest.raises(ValidationError):
        CoverTemplate(
            template_id="template-1",
            template_name="template",
            template_formula="formula",
            production_recipe={
                "negative_prompt": "No copied face, voice, watermark, logo, exact room, exact outfit, exact cover text, exact composition."
            },
            representative_samples=[{"content": {"metrics": {"like_count": 1000}}}],
            performance_hint={},
        )


def test_topic_cover_production_plan_requires_negative_prompt() -> None:
    plan = TopicCoverProductionPlan(
        topic_id="topic_1",
        suggested_title="3个AI工具让周报自动完成",
        selected_cover_template="结果承诺型封面",
        cover_copy={"headline": "周报自动完成", "subheadline": "3个AI工具"},
        image_generation_prompt="Original workplace creator with clean desktop and title safe area.",
        layout={
            "canvas": "9:16",
            "subject_area": "left 45%",
            "text_area": "right 55%",
            "font_style": "粗黑体",
            "safe_area": "避开底部平台UI",
        },
        negative_prompt="No copied face, voice, watermark, logo, exact room, exact outfit, exact benchmark cover text, or exact composition.",
        adaptation_notes=["学习结构，不复制表达。"],
    )
    assert plan.cover_copy["headline"] == "周报自动完成"
