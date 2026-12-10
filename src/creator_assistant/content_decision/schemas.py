"""Domain schemas for the New Account Content Decision System.

``NewAccountBrief`` is the user-facing input (Pydantic model: validated + cleaned).
The rest are frozen dataclasses for the deterministic pipeline: evidence items,
scored topic opportunities, calendar drafts, per-topic execution briefs, and the
final assembled result. Frozen dataclasses keep the pipeline output immutable once
computed — scoring/planning are pure functions of their inputs.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from creator_assistant.cover_semantics.schemas import (
    PillarCoverRecommendation,
    TopicCoverProductionPlan,
)

SUPPORTED_PLATFORMS = {"douyin", "xiaohongshu", "youtube"}


class NewAccountBrief(BaseModel):
    """User-submitted brief describing the new account to plan for.

    Non-commerce by default (``exclude_commerce=True``): commerce terms
    (带货/直播/购物车/成交/GMV) are penalized in scoring unless explicitly allowed.
    """

    account_name: str
    vertical: str
    target_audience: str
    platforms: list[str] = Field(default_factory=lambda: ["douyin"])
    benchmark_creator_ids: list[str] = Field(default_factory=list)
    benchmark_group_ids: list[int] = Field(default_factory=list)
    content_goal: str
    persona: str
    production_capacity: str
    preferred_formats: list[str] = Field(default_factory=list)
    excluded_topics: list[str] = Field(default_factory=list)
    tone_examples: list[str] = Field(default_factory=list)
    report_dir: str | None = None
    exclude_commerce: bool = True
    enhance: bool = False  # opt-in LLM copy-polish layer (positioning + titles)

    @field_validator("platforms")
    @classmethod
    def _validate_platforms(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        for item in value:
            platform = item.strip()
            if platform not in SUPPORTED_PLATFORMS:
                raise ValueError(f"不支持的平台：{platform}，请选择 douyin、xiaohongshu 或 youtube。")
            if platform not in cleaned:
                cleaned.append(platform)
        if not cleaned:
            raise ValueError("请至少选择一个平台（douyin、xiaohongshu 或 youtube）。")
        return cleaned

    @field_validator("benchmark_creator_ids")
    @classmethod
    def _normalize_creator_ids(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        for item in value:
            creator_id = item.strip()
            if creator_id and creator_id not in cleaned:
                cleaned.append(creator_id)
        return cleaned


@dataclass(frozen=True)
class BenchmarkEvidenceItem:
    """One piece of benchmark content with its latest engagement metrics.

    ``paradigm_hints`` carries the creator's latest paradigm outputs (hook/cover/title)
    so the planner can reference how the benchmark account opens/structures titles.
    ``multimodal_evidence`` carries the latest persisted multimodal analysis for
    this content (cover_style/video_structure/audio_style/generation_assets), if any.
    """

    platform: str
    creator_id: str
    content_id: str
    title: str
    like_count: int
    comment_count: int
    share_count: int
    favorite_count: int
    view_count: int | None
    topic_tags: list[str] = field(default_factory=list)
    paradigm_hints: dict[str, Any] = field(default_factory=dict)
    multimodal_evidence: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class TopicOpportunityDraft:
    """A scored candidate topic derived from benchmark evidence."""

    topic_id: str
    topic_name: str
    pillar: str
    evidence_ids: list[str]
    score: float
    score_breakdown: dict[str, float]
    rationale: str
    risk_notes: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ContentCalendarDraft:
    """One day's planned post in the 30-day calendar."""

    day: int
    topic_id: str
    suggested_title: str
    format: str
    objective: Literal["test", "amplify", "differentiate", "stabilize"]


@dataclass(frozen=True)
class ExecutionBriefDraft:
    """Executable brief for one topic: hook, titles, cover, structure, refs."""

    topic_id: str
    opening_hook: str
    title_options: list[str]
    cover_direction: str
    structure: list[str]
    benchmark_references: list[str]
    avoid_copying: str


@dataclass(frozen=True)
class ContentDecisionResult:
    """Final assembled decision output for a new account."""

    brief: NewAccountBrief
    positioning_summary: str
    pillars: list[str]
    opportunities: list[TopicOpportunityDraft]
    calendar: list[ContentCalendarDraft]
    execution_briefs: list[ExecutionBriefDraft]
    warnings: list[str]
    # Carried through so the reporter can render multimodal evidence + the
    # generation-asset package. Pure data, no LLM, no DB.
    evidence: list[BenchmarkEvidenceItem] = field(default_factory=list)
    cover_recommendations: list[PillarCoverRecommendation] = field(default_factory=list)
    cover_production_plans: list[TopicCoverProductionPlan] = field(default_factory=list)
