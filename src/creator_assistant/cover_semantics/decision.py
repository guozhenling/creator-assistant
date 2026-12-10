"""Cover recommendation builders for content decision results.

This module stays deterministic: it transforms already-aggregated cover
paradigm templates into recommendation and production-plan data without LLMs,
DB access, or metric-causality claims.
"""

from __future__ import annotations

from typing import Any

from creator_assistant.content_decision.schemas import ExecutionBriefDraft, NewAccountBrief
from creator_assistant.cover_semantics.schemas import (
    AccountCoverParadigm,
    CoverTemplate,
    PillarCoverRecommendation,
    TopicCoverProductionPlan,
    VerticalCoverParadigm,
)

NEGATIVE_PROMPT_BOUNDARY = (
    "Do not copy the face, voice, watermark, logo, exact room, exact outfit or clothing, "
    "exact cover text, or exact composition; create original assets for the new account."
)
WEAK_ASSOCIATION_HINT = "弱关联参考，不做因果判断；仅迁移结构原则，不复制对标账号的受保护元素。"
_MAX_TEMPLATES_PER_PILLAR = 3


def build_pillar_cover_recommendations(
    pillars: list[str],
    vertical_paradigm: VerticalCoverParadigm | AccountCoverParadigm | None,
) -> list[PillarCoverRecommendation]:
    """Select up to three reusable cover templates for each pillar."""
    if vertical_paradigm is None or not vertical_paradigm.template_library:
        return []

    recommendations: list[PillarCoverRecommendation] = []
    for pillar in pillars:
        selected = _select_templates_for_pillar(
            pillar,
            vertical_paradigm.template_library,
        )
        if not selected:
            continue
        recommendations.append(
            PillarCoverRecommendation(
                pillar=pillar,
                recommended_templates=[_recommendation_from_template(template) for template in selected],
            )
        )
    return recommendations


def build_topic_cover_plans(
    execution_briefs: list[ExecutionBriefDraft],
    recommendations: list[PillarCoverRecommendation],
    brief: NewAccountBrief,
) -> list[TopicCoverProductionPlan]:
    """Build one cover production plan per execution brief from the first template."""
    template = _first_recommended_template(recommendations)
    if template is None:
        return []

    plans: list[TopicCoverProductionPlan] = []
    for execution_brief in execution_briefs:
        title = execution_brief.title_options[0] if execution_brief.title_options else execution_brief.topic_id
        headline = _headline_for_title(title, brief.account_name)
        cover_copy = {
            "headline": headline,
            "subheadline": _subheadline_for_brief(execution_brief, brief),
            "copywriting_pattern": template.get("copywriting_pattern", ""),
        }
        plans.append(
            TopicCoverProductionPlan(
                topic_id=execution_brief.topic_id,
                suggested_title=title,
                selected_cover_template=str(template.get("template_name") or ""),
                cover_copy=cover_copy,
                image_generation_prompt=_build_image_prompt(
                    execution_brief=execution_brief,
                    template=template,
                    brief=brief,
                ),
                layout=_build_layout(template),
                negative_prompt=NEGATIVE_PROMPT_BOUNDARY,
                adaptation_notes=[
                    "Original benchmark inspiration: use only the reusable template logic and weak-association hint.",
                    (
                        f"New account adaptation: rewrite for {brief.account_name}, "
                        f"{brief.vertical}, {brief.target_audience}, and persona {brief.persona}."
                    ),
                    execution_brief.avoid_copying,
                ],
            )
        )
    return plans


def _select_templates_for_pillar(
    pillar: str,
    templates: list[CoverTemplate],
) -> list[CoverTemplate]:
    matching = [template for template in templates if _template_matches_pillar(template, pillar)]
    pool = matching or templates
    return pool[:_MAX_TEMPLATES_PER_PILLAR]


def _template_matches_pillar(template: CoverTemplate, pillar: str) -> bool:
    normalized_pillar = pillar.lower()
    for topic in template.best_for_topics:
        normalized_topic = str(topic).lower()
        if normalized_topic in normalized_pillar or normalized_pillar in normalized_topic:
            return True
    return False


def _recommendation_from_template(template: CoverTemplate) -> dict[str, Any]:
    recipe = template.production_recipe
    return {
        "template_id": template.template_id,
        "template_name": template.template_name,
        "template_formula": template.template_formula,
        "best_for_topics": list(template.best_for_topics),
        "copywriting_pattern": _copywriting_pattern(template),
        "composition_rule": dict(template.composition_rule),
        "text_rule": dict(template.text_rule),
        "visual_anchor_rule": dict(template.visual_anchor_rule),
        "color_lighting_rule": dict(template.color_lighting_rule),
        "image_prompt_template": str(recipe.get("image_prompt_template") or ""),
        "layout_guidance": str(recipe.get("layout_guidance") or ""),
        "negative_prompt": NEGATIVE_PROMPT_BOUNDARY,
        "adaptation_notes": list(recipe.get("adaptation_notes") or []),
        "weak_association_hint": WEAK_ASSOCIATION_HINT,
    }


def _copywriting_pattern(template: CoverTemplate) -> str:
    copywriting_templates = template.production_recipe.get("copywriting_templates") or []
    if copywriting_templates:
        return str(copywriting_templates[0])
    headline_pattern = template.text_rule.get("headline_pattern")
    if headline_pattern:
        return str(headline_pattern)
    return template.template_formula


def _first_recommended_template(
    recommendations: list[PillarCoverRecommendation],
) -> dict[str, Any] | None:
    for recommendation in recommendations:
        if recommendation.recommended_templates:
            return dict(recommendation.recommended_templates[0])
    return None


def _headline_for_title(title: str, account_name: str) -> str:
    return f"{account_name}: {title[:24]}"


def _subheadline_for_brief(
    execution_brief: ExecutionBriefDraft,
    brief: NewAccountBrief,
) -> str:
    return f"{brief.vertical} / {execution_brief.cover_direction[:28]}"


def _build_image_prompt(
    *,
    execution_brief: ExecutionBriefDraft,
    template: dict[str, Any],
    brief: NewAccountBrief,
) -> str:
    return (
        f"Create an original 9:16 cover for the new account {brief.account_name}. "
        f"Vertical: {brief.vertical}. Target audience: {brief.target_audience}. "
        f"Persona: {brief.persona}. "
        f"Original benchmark inspiration: template '{template.get('template_name')}' "
        f"uses {template.get('template_formula')} and copywriting pattern "
        f"'{template.get('copywriting_pattern')}'. "
        f"New account adaptation: adapt the structure to topic {execution_brief.topic_id}, "
        f"title '{execution_brief.title_options[0] if execution_brief.title_options else execution_brief.topic_id}', "
        f"cover direction '{execution_brief.cover_direction}', and opening hook "
        f"'{execution_brief.opening_hook}'. "
        "Use original people, location, styling, wording, and layout suitable for the new account."
    )


def _build_layout(template: dict[str, Any]) -> dict[str, Any]:
    return {
        "canvas": "9:16",
        "composition_rule": template.get("composition_rule") or {},
        "text_rule": template.get("text_rule") or {},
        "visual_anchor_rule": template.get("visual_anchor_rule") or {},
        "color_lighting_rule": template.get("color_lighting_rule") or {},
        "layout_guidance": template.get("layout_guidance") or "",
        "safe_area": "Keep text inside platform-safe area and away from bottom UI.",
    }
