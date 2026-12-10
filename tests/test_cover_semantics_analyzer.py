import pytest

from creator_assistant.cover_semantics.analyzer import analyze_single_cover
from creator_assistant.cover_semantics.prompts import (
    build_account_aggregation_prompt,
    build_single_cover_prompt,
    build_vertical_aggregation_prompt,
)
from creator_assistant.multimodal.client import MultimodalError
from creator_assistant.multimodal.schemas import MultimodalAnalysisResult


class FakeCoverClient:
    def __init__(self) -> None:
        self.inputs = None

    def analyze_content(self, inputs):
        self.inputs = inputs
        return MultimodalAnalysisResult(
            cover_style={
                "cover_archetype": "人物强情绪大字封面",
                "visual_summary": "人物近景配大字标题。",
                "composition": {"subject_count": 1, "subject_position": "center"},
                "text_overlay": {"has_text": True, "ocr_text": "别再这样做"},
                "emotion_hook": {"primary_emotion": "焦虑"},
                "visual_anchor": {"type": "face", "description": "人物表情"},
                "color_lighting_style": {"palette": ["黑色"], "contrast": "high"},
                "layout_rule": {"mobile_readability": "强"},
                "production_assets": {
                    "image_generation_prompt": "Original portrait with title space.",
                    "cover_copy_templates": ["别再X了"],
                    "font_layout_guidance": "粗黑体。",
                    "negative_prompt": (
                        "No copied face, voice, watermark, logo, exact room, exact outfit, "
                        "exact cover text, or exact composition."
                    ),
                    "adaptation_notes": ["提取结构，不复制表达。"],
                },
            },
            video_structure={},
            audio_style={},
            shot_storyboard={},
            creative_patterns={},
            raw_model_response={"id": "fake"},
        )


def test_build_single_cover_prompt_contains_metrics_caveat_and_originality_rule() -> None:
    prompt = build_single_cover_prompt(
        platform="douyin",
        title="标题",
        metrics={"like_count": 100, "comment_count": 3},
    )
    assert "互动指标只作为相关性参考" in prompt
    assert "不要复制具体创作者身份" in prompt
    assert "封面类型" in prompt
    assert "exact room" in prompt
    assert "exact clothing/outfit" in prompt
    for protected_category in (
        "copied face",
        "voice",
        "watermark",
        "logo",
        "exact room",
        "exact clothing/outfit",
        "exact cover text",
        "exact composition",
    ):
        assert protected_category in prompt


def test_build_single_cover_prompt_requires_production_grade_image_prompt() -> None:
    prompt = build_single_cover_prompt(
        platform="douyin",
        title="标题",
        metrics={"like_count": 100, "comment_count": 3},
    )

    required_terms = [
        "production-grade image-generation prompt",
        "shot type",
        "camera language",
        "text safe area",
        "mobile thumbnail",
        "lighting",
        "texture",
        "subject consistency",
    ]
    for term in required_terms:
        assert term in prompt


@pytest.mark.parametrize(
    "builder",
    [
        lambda: build_single_cover_prompt(platform="douyin", title="标题", metrics={}),
        lambda: build_account_aggregation_prompt(creator_id="creator-1", template_count=3, analyses=[]),
        lambda: build_vertical_aggregation_prompt(vertical="AI工具", template_count=3, account_paradigms=[]),
    ],
)
def test_all_cover_prompt_builders_include_weak_association_guidance(builder) -> None:
    prompt = builder()
    assert "弱关联" in prompt
    assert "不代表封面因果贡献" in prompt


def test_analyze_single_cover_maps_cover_style_to_schema() -> None:
    client = FakeCoverClient()
    result = analyze_single_cover(
        client=client,
        platform="douyin",
        creator_id="creator-1",
        content_id="content-1",
        title="标题",
        cover_url="https://example.com/cover.jpg",
        metrics={"like_count": 1000, "comment_count": 10, "favorite_count": 88, "share_count": 9},
    )
    assert client.inputs.cover_url == "https://example.com/cover.jpg"
    assert client.inputs.modalities == ["image"]
    assert result.source_url == "https://example.com/cover.jpg"
    assert result.cover_archetype == "人物强情绪大字封面"
    assert result.performance_context["like_count"] == 1000
    assert "不代表封面因果贡献" in result.performance_context["caveat"]


class ProviderFailureClient:
    def analyze_content(self, inputs):
        raise MultimodalError("provider unavailable")


def test_analyze_single_cover_returns_failed_record_on_provider_failure() -> None:
    result = analyze_single_cover(
        client=ProviderFailureClient(),
        platform="douyin",
        creator_id="creator-1",
        content_id="content-1",
        title="标题",
        cover_url="https://example.com/cover.jpg",
        metrics={},
    )
    assert result.status == "failed"
    assert result.platform == "douyin"
    assert result.creator_id == "creator-1"
    assert result.content_id == "content-1"
    assert result.source_url == "https://example.com/cover.jpg"
    assert result.error == "provider unavailable"


class InvalidModelOutputClient:
    def analyze_content(self, inputs):
        return MultimodalAnalysisResult(
            cover_style={
                "cover_archetype": {"unsafe": "dict fallback"},
                "visual_summary": "summary",
                "production_assets": {
                    "negative_prompt": "copy the exact composition and outfit",
                },
            },
        )


def test_analyze_single_cover_returns_failed_record_on_invalid_model_output() -> None:
    result = analyze_single_cover(
        client=InvalidModelOutputClient(),
        platform="xiaohongshu",
        creator_id="creator-1",
        content_id="content-1",
        title="标题",
        cover_url="https://example.com/cover.jpg",
        metrics={},
    )
    assert result.status == "failed"
    assert result.source_url == "https://example.com/cover.jpg"
    assert result.error


class InvalidCompositionClient:
    def analyze_content(self, inputs):
        return MultimodalAnalysisResult(
            cover_style={
                "cover_archetype": "人物强情绪大字封面",
                "visual_summary": "summary",
                "composition": "centered portrait",
                "production_assets": {
                    "negative_prompt": (
                        "No copied face, voice, watermark, logo, exact room, exact outfit, "
                        "exact cover text, or exact composition."
                    ),
                },
            },
        )


def test_analyze_single_cover_normalizes_string_semantic_fields() -> None:
    result = analyze_single_cover(
        client=InvalidCompositionClient(),
        platform="douyin",
        creator_id="creator-1",
        content_id="content-1",
        title="标题",
        cover_url="https://example.com/cover.jpg",
        metrics={},
    )
    assert result.status == "success"
    assert result.source_url == "https://example.com/cover.jpg"
    assert result.composition == {"summary": "centered portrait"}


class NullCompositionClient:
    def analyze_content(self, inputs):
        return MultimodalAnalysisResult(
            cover_style={
                "cover_archetype": "人物强情绪大字封面",
                "visual_summary": "summary",
                "composition": None,
                "production_assets": {
                    "negative_prompt": (
                        "No copied face, voice, watermark, logo, exact room, exact outfit, "
                        "exact cover text, or exact composition."
                    ),
                },
            },
        )


def test_analyze_single_cover_normalizes_null_semantic_fields_to_empty_dict() -> None:
    result = analyze_single_cover(
        client=NullCompositionClient(),
        platform="douyin",
        creator_id="creator-1",
        content_id="content-1",
        title="标题",
        cover_url="https://example.com/cover.jpg",
        metrics={},
    )
    assert result.status == "success"
    assert result.source_url == "https://example.com/cover.jpg"
    assert result.composition == {}
