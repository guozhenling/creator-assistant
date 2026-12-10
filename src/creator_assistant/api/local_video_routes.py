"""API routes for local video analysis: upload/submit, list, detail, report.

The submit endpoint is multipart (the upload form posts a file + form
fields); validation rejects unsupported formats and Base64 sizes over the
limit before the workbench task is created. Long-running model calls run
through the existing ``WorkbenchTaskRunner`` so the single-active-task guard
and progress polling apply.
"""

from __future__ import annotations

from pathlib import Path
import uuid

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import PlainTextResponse

from creator_assistant.config import Settings
from creator_assistant.db.repositories import (
    get_local_video_analysis_run,
    list_local_video_analysis_runs,
)
from creator_assistant.db.session import session_scope
from creator_assistant.local_video.media_input import validate_video_file
from creator_assistant.workbench.runner import runner

router = APIRouter(tags=["local-video"])


@router.post("/workbench/tasks/local-video-analysis", summary="提交本地视频分析任务")
async def submit_local_video_analysis(
    video_file: UploadFile = File(...),
    title: str | None = Form(default=None),
    source_platform: str | None = Form(default=None),
    source_note: str | None = Form(default=None),
    tags: str | None = Form(default=None),
    analysis_mode: str = Form(default="full"),
    fps: float = Form(default=2.0),
    media_resolution: str = Form(default="default"),
    generate_assets: bool = Form(default=True),
    retain_video: bool = Form(default=False),
) -> dict:
    raw = await video_file.read()
    validation = validate_video_file(
        video_file.filename or "upload.mp4",
        file_size_bytes=len(raw),
        supplied_content_type=video_file.content_type,
    )
    if not validation.ok:
        raise HTTPException(status_code=400, detail=validation.error_message)
    if analysis_mode not in {"full", "structure", "creative"}:
        raise HTTPException(status_code=400, detail="analysis_mode 必须是 full、structure 或 creative。")
    if media_resolution not in {"default", "max"}:
        raise HTTPException(status_code=400, detail="media_resolution 必须是 default 或 max。")
    if fps < 0.1 or fps > 10:
        raise HTTPException(status_code=400, detail="fps 必须在 0.1 到 10 之间。")

    upload_dir = Path("work/local-videos/uploads")
    upload_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"{uuid.uuid4().hex}{validation.extension}"
    video_path = upload_dir / safe_name
    video_path.write_bytes(raw)
    tag_list = [item.strip() for item in (tags or "").split(",") if item.strip()]
    return runner.submit_local_video_analysis(
        video_path=video_path,
        original_filename=validation.filename,
        mime_type=validation.mime_type,
        file_size_bytes=validation.file_size_bytes,
        base64_size_bytes=validation.base64_size_bytes,
        source_platform=source_platform or None,
        title=title or Path(validation.filename).stem,
        source_note=source_note or None,
        tags=tag_list,
        analysis_mode=analysis_mode,
        fps=fps,
        media_resolution=media_resolution,
        generate_assets=generate_assets,
        retain_video=retain_video,
    )


@router.get("/local-video/analyses", summary="列出本地视频分析")
def list_local_video_analyses(limit: int = 20, offset: int = 0) -> dict:
    with session_scope(Settings().database_url) as session:
        rows = list_local_video_analysis_runs(session, limit=limit, offset=offset)
        return {"runs": [_serialize_run(row) for row in rows]}


@router.get("/local-video/analyses/{run_id}", summary="查看本地视频分析详情")
def get_local_video_analysis(run_id: str) -> dict:
    with session_scope(Settings().database_url) as session:
        row = get_local_video_analysis_run(session, run_id)
        if row is None:
            raise HTTPException(status_code=404, detail="本地视频分析不存在。")
        return _serialize_run(row, detail=True)


@router.get(
    "/local-video/analyses/{run_id}/report",
    response_class=PlainTextResponse,
    summary="下载本地视频分析报告",
)
def get_local_video_report(run_id: str):
    with session_scope(Settings().database_url) as session:
        row = get_local_video_analysis_run(session, run_id)
        if row is None:
            raise HTTPException(status_code=404, detail="本地视频分析不存在。")
        return row.markdown_report or ""


def _serialize_run(row, *, detail: bool = False) -> dict:
    payload = {
        "run_id": row.run_id,
        "title": row.source_title,
        "source_platform": row.source_platform,
        "analysis_status": row.analysis_status,
        "parse_status": row.parse_status,
        "model_name": row.model_name,
        "original_filename": row.original_filename,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "report_path": row.report_path,
    }
    if detail:
        payload.update(
            {
                "summary": row.summary_json,
                "hook": row.hook_json,
                "storyboard": row.storyboard_json,
                "visual_style": row.visual_style_json,
                "audio_style": row.audio_style_json,
                "retention": row.retention_json,
                "creative_patterns": row.creative_patterns_json,
                "generation_assets": row.generation_assets_json,
                "error_message": row.error_message,
            }
        )
    return payload
