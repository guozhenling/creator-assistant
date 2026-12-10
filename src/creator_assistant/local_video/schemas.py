"""Pydantic schemas for the local video analysis domain.

Task 1 only needs ``VideoFileValidation``; Task 3 appends the request/output
shapes used by the analyzer.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class VideoFileValidation(BaseModel):
    """Validation result for a local video before sending it to a model."""

    ok: bool
    filename: str
    extension: str
    mime_type: str
    file_size_bytes: int = Field(ge=0)
    base64_size_bytes: int = Field(ge=0)
    error_message: str | None = None


AnalysisMode = Literal["full", "structure", "creative"]
MediaResolution = Literal["default", "max"]


class LocalVideoAnalysisRequest(BaseModel):
    """Request shape for analyzing one user-uploaded local video."""

    run_id: str
    title: str | None = None
    source_platform: str | None = None
    mime_type: str
    analysis_mode: AnalysisMode = "full"
    fps: float = Field(default=2.0, ge=0.1, le=10)
    media_resolution: MediaResolution = "default"
    generate_assets: bool = True


class LocalVideoAnalysisOutput(BaseModel):
    """Analyzer output: structured sections + Markdown report + status.

    ``analysis_status`` distinguishes a clean structured parse (``success``)
    from a useful-but-markdown-only fallback (``partial_success``) or a hard
    failure (``failed``). The Markdown report and raw model response are
    persisted even when structured JSON parsing fails.
    """

    analysis_status: Literal["success", "partial_success", "failed"]
    parse_status: Literal["structured", "repaired", "markdown_fallback", "failed"]
    summary: dict = Field(default_factory=dict)
    hook: dict = Field(default_factory=dict)
    storyboard: dict = Field(default_factory=dict)
    visual_style: dict = Field(default_factory=dict)
    audio_style: dict = Field(default_factory=dict)
    retention: dict = Field(default_factory=dict)
    creative_patterns: dict = Field(default_factory=dict)
    generation_assets: dict = Field(default_factory=dict)
    markdown_report: str
    raw_model_response: dict = Field(default_factory=dict)
    error_message: str | None = None
