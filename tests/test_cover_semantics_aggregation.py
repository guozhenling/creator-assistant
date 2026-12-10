from creator_assistant.cover_semantics.aggregation import (
    aggregate_account_cover_paradigm,
    aggregate_vertical_cover_paradigm,
)
from creator_assistant.cover_semantics.schemas import (
    SingleCoverAnalysis,
)

NEGATIVE_PROMPT = (
    "Do not copy the face, voice, watermark, logo, exact room, exact outfit or clothing, "
    "exact cover text, or exact composition; create original assets."
)


def _analysis(
    content_id: str,
    archetype: str,
    likes: int,
    *,
    creator_id: str = "creator-1",
) -> SingleCoverAnalysis:
    return SingleCoverAnalysis(
        platform="douyin",
        creator_id=creator_id,
        content_id=content_id,
        source_url=f"https://example.test/{content_id}.jpg",
        cover_archetype=archetype,
        visual_summary=f"{archetype} sample",
        composition={"subject_scale": "close_up"},
        text_overlay={"headline_structure": "反差悬念"},
        emotion_hook={"primary_emotion": "焦虑"},
        visual_anchor={"type": "face"},
        color_lighting_style={"contrast": "high"},
        layout_rule={"mobile_readability": "强"},
        production_assets={
            "image_generation_prompt": "Original portrait with safe title area.",
            "cover_copy_templates": ["别再X了"],
            "font_layout_guidance": "粗黑体。",
            "negative_prompt": NEGATIVE_PROMPT,
            "adaptation_notes": ["按新账号重写。"],
        },
        performance_context={
            "like_count": likes,
            "comment_count": 0,
            "favorite_count": 0,
            "share_count": 0,
            "view_count": None,
            "performance_label": "high" if likes > 500 else "medium",
            "caveat": "互动表现仅作相关性参考，不代表封面因果贡献",
        },
    )


def test_aggregate_account_groups_by_archetype_and_limits_templates() -> None:
    result = aggregate_account_cover_paradigm(
        platform="douyin",
        creator_id="creator-1",
        analyses=[
            _analysis("c1", "人物强情绪大字封面", 1000),
            _analysis("c2", "人物强情绪大字封面", 800),
            _analysis("c3", "结果承诺型封面", 300),
        ],
        requested_items=20,
        failed_items=2,
        template_count=1,
    )

    assert result.scope == "account"
    assert result.analysis_depth.model_dump() == {
        "requested_items": 20,
        "analyzed_items": 3,
        "failed_items": 2,
        "template_count": 1,
    }
    assert [template.template_name for template in result.template_library] == ["人物强情绪大字封面"]
    assert result.template_library[0].performance_hint["note"] == "弱关联，不做因果判断"
    assert len(result.template_library[0].representative_samples) == 2
    assert result.risks == ["2 个封面分析失败，已从成功样本聚合。"]

    low_sample = aggregate_account_cover_paradigm(
        platform="douyin",
        creator_id="creator-1",
        analyses=[_analysis("c1", "人物强情绪大字封面", 1000)],
        requested_items=20,
        failed_items=0,
        template_count=1,
    )
    assert low_sample.risks == ["有效封面样本不足，范式仅供参考。"]


def test_aggregate_account_expands_image_prompt_template_for_generation_tools() -> None:
    result = aggregate_account_cover_paradigm(
        platform="douyin",
        creator_id="creator-1",
        analyses=[
            _analysis("c1", "人物强情绪大字封面", 1000),
            _analysis("c2", "人物强情绪大字封面", 800),
        ],
        requested_items=20,
        failed_items=0,
        template_count=1,
    )

    prompt = result.template_library[0].production_recipe["image_prompt_template"]
    assert len(prompt.split()) >= 70
    for term in (
        "vertical short-video cover",
        "shot type",
        "camera language",
        "text safe area",
        "mobile thumbnail",
        "lighting",
        "texture",
        "subject consistency",
        "original adaptation",
    ):
        assert term in prompt


def test_aggregate_account_ignores_failed_analysis_records() -> None:
    failed = SingleCoverAnalysis(
        platform="douyin",
        creator_id="creator-1",
        content_id="failed",
        source_url="https://example.test/failed.jpg",
        status="failed",
        error="provider unavailable",
    )

    result = aggregate_account_cover_paradigm(
        platform="douyin",
        creator_id="creator-1",
        analyses=[_analysis("c1", "同类封面", 100), failed],
        requested_items=20,
        failed_items=1,
        template_count=5,
    )

    assert result.analysis_depth.analyzed_items == 1
    assert result.template_library[0].representative_samples[0]["content_id"] == "c1"


def test_aggregate_vertical_merges_templates_and_counts_distinct_accounts() -> None:
    first = aggregate_account_cover_paradigm(
        platform="douyin",
        creator_id="creator-1",
        analyses=[_analysis("c1", "人物强情绪大字封面", 1000)],
        requested_items=20,
        failed_items=0,
        template_count=1,
    )
    second = aggregate_account_cover_paradigm(
        platform="xiaohongshu",
        creator_id="creator-2",
        analyses=[
            _analysis("c2", "人物强情绪大字封面", 900, creator_id="creator-2"),
            _analysis("c3", "结果承诺型封面", 700, creator_id="creator-2"),
        ],
        requested_items=20,
        failed_items=0,
        template_count=2,
    )

    vertical = aggregate_vertical_cover_paradigm(
        vertical="AI工具",
        account_paradigms=[first, second],
        template_count=1,
    )

    assert vertical.scope == "vertical"
    assert vertical.vertical == "AI工具"
    assert vertical.platforms == ["douyin", "xiaohongshu"]
    assert vertical.source_accounts == [
        {"platform": "douyin", "creator_id": "creator-1"},
        {"platform": "xiaohongshu", "creator_id": "creator-2"},
    ]
    assert vertical.template_library[0].template_name == "人物强情绪大字封面"
    assert vertical.template_library[0].performance_hint["cross_account_support"] == 2
    assert "弱关联" in vertical.selection_guidance["for_new_account"]
    assert "不代表封面因果贡献" in vertical.selection_guidance["metric_caveat"]


def test_aggregate_account_is_deterministic_for_reordered_inputs() -> None:
    first_order = [
        _analysis("c3", "结果承诺型封面", 300),
        _analysis("c1", "人物强情绪大字封面", 1000),
        _analysis("c2", "人物强情绪大字封面", 800),
    ]
    second_order = list(reversed(first_order))

    first = aggregate_account_cover_paradigm(
        platform="douyin",
        creator_id="creator-1",
        analyses=first_order,
        requested_items=20,
        failed_items=0,
        template_count=2,
    )
    second = aggregate_account_cover_paradigm(
        platform="douyin",
        creator_id="creator-1",
        analyses=second_order,
        requested_items=20,
        failed_items=0,
        template_count=2,
    )

    assert [template.template_name for template in first.template_library] == [
        template.template_name for template in second.template_library
    ]
    assert first.template_library[0].representative_samples == second.template_library[0].representative_samples
