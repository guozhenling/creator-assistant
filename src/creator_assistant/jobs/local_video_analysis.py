"""Workbench-compatible local video analysis job wrapper (Task 4).

Thin: builds the default Mimo client from Settings and delegates to
``analyze_local_video``. Tests inject a fake analyzer so they never hit a
real model API.
"""

from __future__ import annotations

from pathlib import Path
import uuid

from creator_assistant.config import Settings, get_default_reports_dir
from creator_assistant.db.repositories import (
    create_local_video_analysis_run,
    update_local_video_analysis_run,
)
from creator_assistant.db.session import session_scope
from creator_assistant.local_video.analyzer import analyze_local_video
from creator_assistant.local_video.schemas import LocalVideoAnalysisOutput, LocalVideoAnalysisRequest
from creator_assistant.multimodal.adapters import MimoMultimodalClient
from creator_assistant.workbench.types import ProgressCallback, null_progress


def run_local_video_analysis(
    *,
    database_url: str,
    video_path: Path,
    original_filename: str,
    mime_type: str,
    file_size_bytes: int,
    base64_size_bytes: int,
    source_platform: str | None,
    title: str | None,
    source_note: str | None,
    tags: list[str],
    analysis_mode: str,
    fps: float,
    media_resolution: str,
    generate_assets: bool,
    retain_video: bool,
    report_dir: Path | None = None,
    analyzer=analyze_local_video,
    progress: ProgressCallback = null_progress,
) -> dict:
    """Run local video analysis for one uploaded video.

    Returns a summary dict with run_id, analysis_status, and report_path.
    The analyzer is injectable (tests) and defaults to the real
    ``analyze_local_video`` function. The DB row is created up front (pending),
    updated with results on success, or marked failed on exception — never
    fake success.
    """
    settings = Settings()
    run_id = uuid.uuid4().hex
    report_dir = report_dir or get_default_reports_dir()
    report_dir.mkdir(parents=True, exist_ok=True)

    if progress:
        progress("validating", "info", "本地视频任务已创建")

    with session_scope(database_url) as session:
        create_local_video_analysis_run(
            session,
            run_id=run_id,
            source_platform=source_platform,
            source_title=title,
            source_note=source_note,
            tags=tags,
            original_filename=original_filename,
            mime_type=mime_type,
            file_size_bytes=file_size_bytes,
            base64_size_bytes=base64_size_bytes,
            local_video_path=str(video_path) if retain_video else None,
            retain_video=retain_video,
            model_provider=settings.multimodal_provider,
            model_name=settings.multimodal_model,
            fps=fps,
            media_resolution=media_resolution,
            analysis_mode=analysis_mode,
        )

    if progress:
        progress("encoding_video", "info", "正在读取并编码本地视频")
    raw_video = video_path.read_bytes()
    client = MimoMultimodalClient(
        base_url=settings.multimodal_base_url,
        api_key=settings.multimodal_api_key or "",
        model=settings.multimodal_model,
        timeout_seconds=180,
    )
    request = LocalVideoAnalysisRequest(
        run_id=run_id,
        title=title,
        source_platform=source_platform,
        mime_type=mime_type,
        analysis_mode=analysis_mode,  # type: ignore[arg-type]
        fps=fps,
        media_resolution=media_resolution,  # type: ignore[arg-type]
        generate_assets=generate_assets,
    )
    try:
        if progress:
            progress("calling_model", "info", "正在调用多模态模型分析视频")
        output: LocalVideoAnalysisOutput = analyzer(raw_video=raw_video, request=request, client=client)
        from creator_assistant.storage.report_catalog import build_report_filename

        report_path = report_dir / build_report_filename(
            "local_video",
            source_name=title or source_platform or run_id,
        )
        report_path.write_text(output.markdown_report, encoding="utf-8")
        with session_scope(database_url) as session:
            update_local_video_analysis_run(
                session,
                run_id,
                analysis_status=output.analysis_status,
                parse_status=output.parse_status,
                summary_json=output.summary,
                hook_json=output.hook,
                storyboard_json=output.storyboard,
                visual_style_json=output.visual_style,
                audio_style_json=output.audio_style,
                retention_json=output.retention,
                creative_patterns_json=output.creative_patterns,
                generation_assets_json=output.generation_assets,
                markdown_report=output.markdown_report,
                report_path=str(report_path),
                raw_model_response_json=output.raw_model_response,
                error_message=output.error_message,
            )
        if not retain_video:
            video_path.unlink(missing_ok=True)
        if progress:
            progress(
                "completed",
                "info",
                "本地视频分析完成",
                details={"report_path": str(report_path), "run_id": run_id},
            )
        return {
            "run_id": run_id,
            "analysis_status": output.analysis_status,
            "report_path": str(report_path),
            "report_name": report_path.name,
        }
    except Exception as exc:
        with session_scope(database_url) as session:
            update_local_video_analysis_run(
                session,
                run_id,
                analysis_status="failed",
                parse_status="failed",
                error_message=str(exc),
            )
        # Clean up the uploaded original unless the user asked to retain it
        # (Global Constraints: do not retain the uploaded video unless
        # retain_video=true — applies on failure too).
        if not retain_video:
            video_path.unlink(missing_ok=True)
        raise
