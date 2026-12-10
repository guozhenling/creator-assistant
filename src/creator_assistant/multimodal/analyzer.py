"""Multimodal content analyzer (Task 3).

Selects a creator's content, skips analyses that already exist (when asked),
calls the multimodal client, validates the result, and persists either a
success row or a failed row (never a fake-success row). The client is injected
so tests use a fake; production wires the Mimo stub (which raises until the
real adapter lands).
"""

from __future__ import annotations

from collections.abc import Callable

from sqlalchemy.orm import Session

from creator_assistant.db.models import ContentItem
from creator_assistant.db.repositories import (
    create_content_multimodal_analysis,
    get_content_multimodal_analysis,
)
from creator_assistant.multimodal.client import MultimodalClient, MultimodalError
from creator_assistant.multimodal.media import extract_media_urls
from creator_assistant.multimodal.schemas import MultimodalContentInput

Progress = Callable[..., None]


def analyze_creator_content(
    session: Session,
    *,
    platform: str,
    creator_id: str,
    limit: int,
    model_provider: str,
    model_name: str,
    modalities: list[str],
    skip_existing: bool,
    generate_assets: bool,
    client: MultimodalClient,
    progress: Callable[..., None] | None = None,
) -> dict:
    """Analyze up to ``limit`` of a creator's content items with the multimodal client.

    Returns a summary dict {created, failed, skipped, total}. Per-item failures
    persist a failed row and keep going — one bad item must not abort the batch.
    """
    progress = progress or (lambda *args, **kwargs: None)
    progress("loading_content", "info", "正在读取已导入内容")
    items = (
        session.query(ContentItem)
        .filter_by(platform=platform, creator_id=creator_id)
        .order_by(ContentItem.id.desc())
        .limit(limit)
        .all()
    )
    summary = {"created": 0, "failed": 0, "skipped": 0, "total": len(items)}
    for item in items:
        existing = get_content_multimodal_analysis(session, platform=platform, content_id=item.content_id)
        if existing is not None and skip_existing:
            summary["skipped"] += 1
            continue
        media = extract_media_urls(item)
        details = item.video_details if isinstance(item.video_details, dict) else {}
        inputs = MultimodalContentInput(
            platform=item.platform,
            creator_id=item.creator_id,
            content_id=item.content_id,
            title=item.title or "",
            description=details.get("description", ""),
            cover_url=media["cover_url"],
            video_url=media["video_url"],
            audio_url=media["audio_url"],
            modalities=modalities,
        )
        try:
            progress(
                "calling_model", "info", f"正在分析内容 {item.content_id}", details={"content_id": item.content_id}
            )
            result = client.analyze_content(inputs)
            if not generate_assets:
                result.generation_assets = None
            create_content_multimodal_analysis(
                session,
                platform=platform,
                creator_id=creator_id,
                content_id=item.content_id,
                model_provider=model_provider,
                model_name=model_name,
                input_modalities=modalities,
                analysis_status="success",
                result=result,
            )
            summary["created"] += 1
        except MultimodalError as exc:
            # Persist a failed row so the failure is visible — never fake success.
            create_content_multimodal_analysis(
                session,
                platform=platform,
                creator_id=creator_id,
                content_id=item.content_id,
                model_provider=model_provider,
                model_name=model_name,
                input_modalities=modalities,
                analysis_status="failed",
                error_message=str(exc),
            )
            summary["failed"] += 1
    progress("saving_results", "info", "多模态分析结果已保存", details=dict(summary))
    return summary
