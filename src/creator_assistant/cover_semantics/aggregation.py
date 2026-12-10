"""Deterministic account and vertical aggregation for cover analyses."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from creator_assistant.cover_semantics.schemas import (
    AccountCoverParadigm,
    CoverTemplate,
    SingleCoverAnalysis,
    VerticalCoverParadigm,
)

METRIC_CAVEAT = "弱关联，不做因果判断"
PRODUCTION_NEGATIVE_PROMPT = (
    "Do not copy the face, voice, watermark, logo, exact room, exact outfit or clothing, "
    "exact cover text, or exact composition; create original assets."
)


def aggregate_account_cover_paradigm(
    *,
    platform: str,
    creator_id: str,
    analyses: list[SingleCoverAnalysis],
    requested_items: int,
    failed_items: int,
    template_count: int,
) -> AccountCoverParadigm:
    """Group successful analyses into the most common account-level templates."""
    successful = [analysis for analysis in analyses if analysis.status == "success"]
    grouped: dict[str, list[SingleCoverAnalysis]] = defaultdict(list)
    for analysis in successful:
        grouped[analysis.cover_archetype or "unknown"].append(analysis)

    ordered_groups = sorted(grouped.items(), key=lambda pair: (-len(pair[1]), pair[0]))
    templates = [
        _template_from_group(
            template_id=f"account_{creator_id}_template_{index}",
            template_name=name,
            analyses=items,
        )
        for index, (name, items) in enumerate(ordered_groups[:template_count], start=1)
    ]

    risks: list[str] = []
    if len(successful) < 3:
        risks.append("有效封面样本不足，范式仅供参考。")
    if failed_items:
        risks.append(f"{failed_items} 个封面分析失败，已从成功样本聚合。")

    return AccountCoverParadigm(
        platform=platform,
        creator_id=creator_id,
        analysis_depth={
            "requested_items": requested_items,
            "analyzed_items": len(successful),
            "failed_items": failed_items,
            "template_count": len(templates),
        },
        template_library=templates,
        account_style_summary="；".join(template.template_formula for template in templates),
        risks=risks,
    )


def aggregate_vertical_cover_paradigm(
    *,
    vertical: str,
    account_paradigms: list[AccountCoverParadigm],
    template_count: int,
) -> VerticalCoverParadigm:
    """Merge account templates and rank them by distinct-account support."""
    grouped: dict[str, list[tuple[AccountCoverParadigm, CoverTemplate]]] = defaultdict(list)
    for account in account_paradigms:
        for template in account.template_library:
            grouped[template.template_name].append((account, template))

    ordered_groups = sorted(
        grouped.items(),
        key=lambda pair: (-len(_distinct_account_keys(pair[1])), pair[0]),
    )
    templates: list[CoverTemplate] = []
    for index, (name, entries) in enumerate(ordered_groups[:template_count], start=1):
        entries = sorted(entries, key=lambda entry: _template_sort_key(entry[0], entry[1]))
        base = entries[0][1]
        account_keys = _distinct_account_keys(entries)
        hint = dict(base.performance_hint)
        hint["cross_account_support"] = len(account_keys)
        hint["source_accounts"] = [
            {"platform": platform, "creator_id": creator_id} for platform, creator_id in sorted(account_keys)
        ]
        hint["note"] = METRIC_CAVEAT
        templates.append(
            CoverTemplate(
                template_id=f"vertical_{_slug(vertical)}_template_{index}",
                template_name=name,
                template_formula=base.template_formula,
                best_for_topics=base.best_for_topics,
                composition_rule=base.composition_rule,
                text_rule=base.text_rule,
                visual_anchor_rule=base.visual_anchor_rule,
                color_lighting_rule=base.color_lighting_rule,
                production_recipe=base.production_recipe,
                representative_samples=_merge_samples([entry[1] for entry in entries]),
                performance_hint=hint,
            )
        )

    source_accounts = [
        {"platform": account.platform, "creator_id": account.creator_id}
        for account in sorted(account_paradigms, key=lambda item: (item.platform, item.creator_id))
    ]
    return VerticalCoverParadigm(
        vertical=vertical,
        platforms=sorted({account.platform for account in account_paradigms}),
        source_accounts=source_accounts,
        template_library=templates,
        selection_guidance={
            "for_new_account": "优先选择跨账号出现且高表现样本较多的模板；高表现样本仅作弱关联参考，不代表封面因果贡献。",
            "metric_caveat": "弱关联，不做因果判断，不代表封面因果贡献。",
            "avoid": ["过度依赖单个创作者身份", "复制封面原文"],
        },
    )


def _template_from_group(*, template_id: str, template_name: str, analyses: list[SingleCoverAnalysis]) -> CoverTemplate:
    ordered = sorted(analyses, key=_analysis_sort_key)
    first = ordered[0]
    high_count = sum(1 for analysis in ordered if analysis.performance_context.get("performance_label") == "high")
    return CoverTemplate(
        template_id=template_id,
        template_name=template_name,
        template_formula=f"{template_name}：{first.visual_summary}",
        best_for_topics=_best_for_topics(first),
        composition_rule=first.composition,
        text_rule=first.text_overlay,
        visual_anchor_rule=first.visual_anchor,
        color_lighting_rule=first.color_lighting_style,
        production_recipe={
            "image_prompt_template": _build_production_image_prompt(template_name, ordered),
            "copywriting_templates": first.production_assets.get("cover_copy_templates", []),
            "layout_guidance": first.production_assets.get("font_layout_guidance", ""),
            "negative_prompt": PRODUCTION_NEGATIVE_PROMPT,
            "adaptation_notes": first.production_assets.get("adaptation_notes", []),
        },
        representative_samples=[
            {
                "content_id": analysis.content_id,
                "source_url": analysis.source_url,
                "metrics": performance_context_for_sample(analysis),
                "note": METRIC_CAVEAT,
                "reason": "代表该模板的核心结构",
            }
            for analysis in ordered[:5]
        ],
        performance_hint={
            "sample_size": len(ordered),
            "high_performing_samples": high_count,
            "note": METRIC_CAVEAT,
        },
    )


def performance_context_for_sample(analysis: SingleCoverAnalysis) -> dict[str, Any]:
    return dict(analysis.performance_context)


def _build_production_image_prompt(template_name: str, analyses: list[SingleCoverAnalysis]) -> str:
    first = analyses[0]
    source_prompt = str(first.production_assets.get("image_generation_prompt") or "").strip()
    visual_summaries = " | ".join(
        str(analysis.visual_summary or "").strip() for analysis in analyses[:3] if analysis.visual_summary
    )
    return (
        f"vertical short-video cover, production-grade image-generation prompt for template "
        f"'{template_name}'. shot type: medium shot or close-up selected to fit the topic, with clear "
        f"camera language, stable perspective, strong foreground subject, readable middle-ground story cue, "
        f"and clean background separation. subject consistency: use an original fictional person or object, "
        f"consistent face, hairstyle, clothing direction, and visual identity across generated variants, never "
        f"a benchmark creator. Composition rule: {_compact(first.composition)}; text safe area: reserve a bold "
        f"Chinese headline zone with high contrast, no messy text blocking the picture, mobile thumbnail "
        f"readability first. Visual anchor: {_compact(first.visual_anchor)}. Color palette and lighting: "
        f"{_compact(first.color_lighting_style)}, cinematic lighting, controlled contrast, coherent color palette, "
        f"warm or cool tone chosen by topic emotion. Texture and style quality: photorealistic SLR photography, "
        f"clean edges, high-detail texture, subtle film grain, polished social-media thumbnail finish. "
        f"original adaptation: learn only the reusable structure from samples ({visual_summaries}); do not copy "
        f"exact cover text, exact composition, room, outfit, logo, watermark, or real identity. Source inspiration "
        f"to rewrite, not copy: {source_prompt or 'use the analyzed cover structure as abstract inspiration.'}"
    )


def _compact(value: dict) -> str:
    if not value:
        return "use a clear, simple, mobile-readable arrangement"
    parts = []
    for key, item in value.items():
        parts.append(f"{key}={item}")
    return ", ".join(parts)


def _merge_samples(templates: list[CoverTemplate]) -> list[dict]:
    samples: list[dict] = []
    for template in templates:
        samples.extend(template.representative_samples)
    return samples[:8]


def _distinct_account_keys(
    entries: list[tuple[AccountCoverParadigm, CoverTemplate]],
) -> set[tuple[str, str]]:
    return {(account.platform, account.creator_id) for account, _ in entries}


def _template_sort_key(account: AccountCoverParadigm, template: CoverTemplate) -> tuple[str, str, str]:
    return account.platform, account.creator_id, template.template_id


def _analysis_sort_key(analysis: SingleCoverAnalysis) -> tuple[int, str]:
    likes = analysis.performance_context.get("like_count")
    return (-(int(likes) if likes is not None else -1), analysis.content_id)


def _best_for_topics(analysis: SingleCoverAnalysis) -> list[str]:
    headline = str(analysis.text_overlay.get("headline_structure") or "")
    if "结果" in headline:
        return ["结果展示", "教程", "效率提升"]
    if "悬念" in headline or "冲突" in headline:
        return ["观点争议", "经验反转", "避坑"]
    return ["通用选题"]


def _slug(value: str) -> str:
    return "".join(ch.lower() if ch.isalnum() else "_" for ch in value).strip("_") or "vertical"
