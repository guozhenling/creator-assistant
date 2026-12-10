"""Single-cover adapter for the provider-neutral multimodal boundary."""

from __future__ import annotations

from pydantic import ValidationError

from creator_assistant.cover_semantics.prompts import build_single_cover_prompt
from creator_assistant.cover_semantics.schemas import SingleCoverAnalysis
from creator_assistant.multimodal.client import MultimodalClient, MultimodalError
from creator_assistant.multimodal.schemas import MultimodalContentInput

METRIC_KEYS = ("like_count", "comment_count", "favorite_count", "share_count", "view_count")


def analyze_single_cover(
    *,
    client: MultimodalClient,
    platform: str,
    creator_id: str,
    content_id: str,
    title: str,
    cover_url: str,
    metrics: dict,
) -> SingleCoverAnalysis:
    """Analyze one cover and map the normalized model response to the domain schema."""
    try:
        prompt = build_single_cover_prompt(platform=platform, title=title, metrics=metrics)
        result = client.analyze_content(
            MultimodalContentInput(
                platform=platform,
                creator_id=creator_id,
                content_id=content_id,
                title=title,
                description=prompt,
                cover_url=cover_url,
                modalities=["image"],
            )
        )
        cover_style = dict(result.cover_style or {})
        if cover_style.get("media_unavailable"):
            raise ValueError(_media_unavailable_error(result))
        payload = {
            "platform": platform,
            "creator_id": creator_id,
            "content_id": content_id,
            "source_url": cover_url,
            "cover_archetype": cover_style.get("cover_archetype"),
            "visual_summary": cover_style.get("visual_summary") or cover_style.get("visual_hook") or "",
            "composition": _dict_field(cover_style, "composition"),
            "text_overlay": _dict_field(cover_style, "text_overlay"),
            "emotion_hook": _dict_field(cover_style, "emotion_hook"),
            "visual_anchor": _dict_field(cover_style, "visual_anchor"),
            "color_lighting_style": _dict_field(cover_style, "color_lighting_style"),
            "layout_rule": _dict_field(cover_style, "layout_rule"),
            "production_assets": _dict_field(cover_style, "production_assets"),
            "performance_context": _performance_context(metrics),
            "raw_model_response": result.raw_model_response,
        }
        return SingleCoverAnalysis.model_validate(payload)
    except (MultimodalError, ValidationError, ValueError) as exc:
        return SingleCoverAnalysis(
            platform=platform,
            creator_id=creator_id,
            content_id=content_id,
            source_url=cover_url,
            status="failed",
            error=str(exc),
        )


def _performance_context(metrics: dict) -> dict:
    context = {key: metrics.get(key) for key in METRIC_KEYS}
    context["performance_label"] = metrics.get("performance_label", "unknown")
    context["caveat"] = "互动表现仅作相关性参考，不代表封面因果贡献"
    return context


def _dict_field(payload: dict, key: str) -> dict:
    value = payload.get(key)
    if value is None:
        return {}
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        return {"summary": value}
    return {"value": value}


def _media_unavailable_error(result) -> str:
    reason = ""
    if isinstance(result.creative_patterns, dict):
        reason = str(result.creative_patterns.get("media_fallback_reason") or "")
    return f"cover media unavailable{f': {reason}' if reason else ''}"
