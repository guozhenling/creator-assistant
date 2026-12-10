"""Local video analyzer: prompt construction, provider call, parse, fallback.

Wraps the configured ``MultimodalClient`` (default Mimo) for one uploaded
video. On a clean structured response it maps the provider-neutral
``MultimodalAnalysisResult`` into a ``LocalVideoAnalysisOutput`` and renders a
Markdown report. When the provider raises (e.g. invalid JSON from the model),
a ``markdown_fallback`` callable can produce a useful Markdown report instead
of hard-failing — the run is then ``partial_success``, not ``failed``.

Safety: the analysis description instructs the model to output original
adaptation prompts and forbids copying a real person's face, voice,
watermark, logo, room, outfit, or complete shot sequence.
"""

from __future__ import annotations

from collections.abc import Callable

from creator_assistant.local_video.media_input import build_video_data_url
from creator_assistant.local_video.reporting import render_local_video_report
from creator_assistant.local_video.schemas import (
    LocalVideoAnalysisOutput,
    LocalVideoAnalysisRequest,
)
from creator_assistant.multimodal.schemas import MultimodalContentInput

MarkdownFallback = Callable[[LocalVideoAnalysisRequest, str], str]


def analyze_local_video(
    *,
    raw_video: bytes,
    request: LocalVideoAnalysisRequest,
    client,
    markdown_fallback: MarkdownFallback | None = None,
) -> LocalVideoAnalysisOutput:
    """Run the multimodal client on one local video and assemble the output.

    ``client`` is any object exposing ``analyze_content(inputs) ->
    MultimodalAnalysisResult`` (the ``MultimodalClient`` Protocol). On any
    exception, if ``markdown_fallback`` is supplied the run is salvaged as
    ``partial_success`` with a markdown report; otherwise the exception
    propagates so the caller can persist a failed run.
    """
    data_url = build_video_data_url(raw_video, request.mime_type)
    inputs = MultimodalContentInput(
        platform=request.source_platform or "local",
        creator_id="local-upload",
        content_id=request.run_id,
        title=request.title or request.run_id,
        description=_analysis_description(request),
        video_url=data_url,
        modalities=["video"],
    )
    try:
        result = client.analyze_content(inputs)
    except Exception as exc:  # noqa: BLE001 — fallback keeps useful model output paths alive
        if markdown_fallback is None:
            raise
        markdown = markdown_fallback(request, data_url)
        return LocalVideoAnalysisOutput(
            analysis_status="partial_success",
            parse_status="markdown_fallback",
            markdown_report=markdown,
            error_message=str(exc),
        )

    output = LocalVideoAnalysisOutput(
        analysis_status="success",
        parse_status="structured",
        summary={"core_template": result.creative_patterns.get("replicable_template")},
        hook={"opening_3s": result.video_structure.get("opening_3s")},
        storyboard=result.shot_storyboard,
        visual_style=result.cover_style,
        audio_style=result.audio_style,
        retention={"retention_devices": result.video_structure.get("retention_devices", [])},
        creative_patterns=result.creative_patterns,
        generation_assets=result.generation_assets.model_dump(mode="json") if result.generation_assets else {},
        markdown_report="",
        raw_model_response=result.raw_model_response,
    )
    output.markdown_report = render_local_video_report(request, output)
    return output


def _analysis_description(request: LocalVideoAnalysisRequest) -> str:
    return (
        "本地上传视频分析。请拆解前3秒钩子、分镜结构、画面/封面风格、BGM/声音节奏、"
        "留存设计、可复用创意模式，并输出可用于视频生成工具的原创改编 prompts。"
        "禁止复制具体真人脸、声音、水印、logo、房间、服装或完整镜头序列。"
        f" analysis_mode={request.analysis_mode}; generate_assets={request.generate_assets}."
    )
