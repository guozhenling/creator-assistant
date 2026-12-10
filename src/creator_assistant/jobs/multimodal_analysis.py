"""Workbench-compatible multimodal analysis job wrapper (Task 3).

Thin: builds the default Mimo client from Settings (a stub until the real
adapter lands) and delegates to ``analyze_creator_content``. Tests inject a
fake client so they never hit a real model API.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from creator_assistant.config import Settings
from creator_assistant.multimodal.adapters import MimoMultimodalClient
from creator_assistant.multimodal.analyzer import analyze_creator_content
from creator_assistant.multimodal.client import MultimodalClient
from creator_assistant.workbench.types import ProgressCallback, null_progress


def run_multimodal_analysis(
    session: Session,
    *,
    platform: str,
    creator_id: str,
    limit: int = 20,
    strategy: str = "standard",
    modalities: list[str] | None = None,
    skip_existing: bool = True,
    generate_assets: bool = True,
    client: MultimodalClient | None = None,
    progress: ProgressCallback = null_progress,
) -> dict:
    """Run multimodal analysis for one creator. ``client`` is injectable (tests)."""
    settings = Settings()
    modalities = modalities or ["image", "video", "audio"]
    if client is None:
        client = MimoMultimodalClient(
            base_url=settings.multimodal_base_url,
            api_key=settings.multimodal_api_key or "",
            model=settings.multimodal_model,
        )
    progress("preparing_media", "info", f"准备以 {strategy} 模式分析 {creator_id}")
    return analyze_creator_content(
        session,
        platform=platform,
        creator_id=creator_id,
        limit=limit,
        model_provider=settings.multimodal_provider,
        model_name=settings.multimodal_model,
        modalities=modalities,
        skip_existing=skip_existing,
        generate_assets=generate_assets,
        client=client,
        progress=progress,
    )
