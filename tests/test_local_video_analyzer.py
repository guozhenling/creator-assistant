from creator_assistant.local_video.analyzer import analyze_local_video
from creator_assistant.local_video.schemas import LocalVideoAnalysisRequest
from creator_assistant.multimodal.schemas import GenerationAssets, MultimodalAnalysisResult


class FakeStructuredClient:
    def __init__(self) -> None:
        self.inputs = None

    def analyze_content(self, inputs):
        self.inputs = inputs
        return MultimodalAnalysisResult(
            cover_style={"composition": "低角度团队亮相"},
            video_structure={"opening_3s": "冷色停车场人物入场"},
            audio_style={"bgm_mood": "dark pop"},
            shot_storyboard={"shots": [{"time_range": "0-3s", "visual": "黑衣女子入场"}]},
            creative_patterns={"replicable_template": "氛围开场 -> 团队亮相"},
            generation_assets=GenerationAssets(
                shot_storyboard=[],
                character_prompt="原创团队角色。",
                bgm_prompt="Dark pop.",
                voice_prompt="No narration.",
                cover_prompt="低角度团队海报。",
                video_generation_prompt="生成原创团队亮相短片。",
                negative_prompt="No copied face, voice, watermark, logo, exact room, outfit, or exact shot sequence.",
                adaptation_notes=["改编结构，不复制身份。"],
            ),
            raw_model_response={"id": "ok"},
        )


def test_analyze_local_video_sends_base64_video_and_maps_structured_result() -> None:
    client = FakeStructuredClient()
    output = analyze_local_video(
        raw_video=b"video-bytes",
        request=LocalVideoAnalysisRequest(
            run_id="run-1",
            title="本地视频",
            source_platform="douyin",
            mime_type="video/mp4",
            analysis_mode="full",
            fps=2.0,
            media_resolution="default",
            generate_assets=True,
        ),
        client=client,
    )

    assert client.inputs is not None
    assert client.inputs.video_url.startswith("data:video/mp4;base64,")
    assert client.inputs.modalities == ["video"]
    assert output.analysis_status == "success"
    assert output.parse_status == "structured"
    assert output.summary["core_template"] == "氛围开场 -> 团队亮相"
    assert "No copied face" in output.generation_assets["negative_prompt"]
    assert "# 本地视频多模态分析报告" in output.markdown_report


class FakeMarkdownFallbackClient:
    def analyze_content(self, inputs):
        raise RuntimeError("Mimo response was not valid JSON: Expecting ',' delimiter")


def test_analyze_local_video_can_use_markdown_fallback() -> None:
    output = analyze_local_video(
        raw_video=b"video-bytes",
        request=LocalVideoAnalysisRequest(
            run_id="run-2",
            title="本地视频",
            source_platform="douyin",
            mime_type="video/mp4",
            analysis_mode="full",
            fps=2.0,
            media_resolution="default",
            generate_assets=True,
        ),
        client=FakeMarkdownFallbackClient(),
        markdown_fallback=lambda _request, _data_url: "# fallback report\n\n## 分镜 Prompt\n原创结构。",
    )

    assert output.analysis_status == "partial_success"
    assert output.parse_status == "markdown_fallback"
    assert "fallback report" in output.markdown_report
    assert output.error_message is not None
    assert "Expecting ',' delimiter" in output.error_message


class FakeNoFallbackClient:
    def analyze_content(self, inputs):
        raise RuntimeError("model unreachable")


def test_analyze_local_video_propagates_error_without_fallback() -> None:
    """Without a markdown_fallback, a provider error propagates so the job can
    persist a failed run (never fake success)."""
    import pytest

    with pytest.raises(RuntimeError, match="model unreachable"):
        analyze_local_video(
            raw_video=b"video-bytes",
            request=LocalVideoAnalysisRequest(
                run_id="run-3",
                title="本地视频",
                source_platform="douyin",
                mime_type="video/mp4",
                analysis_mode="full",
                fps=2.0,
                media_resolution="default",
                generate_assets=True,
            ),
            client=FakeNoFallbackClient(),
        )
