"""Render a ContentDecisionResult into a Markdown decision report.

Sections: 账号定位 / 内容支柱 / 选题机会池 (score + evidence) /
30天内容日历 / 单条内容执行卡 / 多模态对标洞察 / 视频生成资产包 /
风险与缺口 (warnings only).
Pure function of the result — no LLM, no DB.
"""

from __future__ import annotations

from creator_assistant.content_decision.schemas import BenchmarkEvidenceItem, ContentDecisionResult


def render_content_decision_report(result: ContentDecisionResult) -> str:
    lines: list[str] = [
        "# 新账号内容决策报告",
        "",
        "## 账号定位",
        "",
        result.positioning_summary,
        "",
        "## 内容支柱",
        "",
    ]
    lines.extend([f"- {pillar}" for pillar in result.pillars])

    lines.extend(["", "## 选题机会池", ""])
    for item in result.opportunities:
        lines.append(f"### {item.topic_name}（得分 {item.score:.1f}）")
        lines.append(f"- 内容支柱：{item.pillar}")
        lines.append(f"- 推荐理由：{item.rationale}")
        evidence = ", ".join(item.evidence_ids) if item.evidence_ids else "暂无"
        lines.append(f"- 证据内容：{evidence}")
        breakdown = " / ".join(f"{k}={v:.1f}" for k, v in item.score_breakdown.items() if k != "total")
        lines.append(f"- 评分明细：{breakdown}")
        lines.append(f"- 风险提示：{'；'.join(item.risk_notes)}")
        lines.append("")

    lines.extend(["## 30天内容日历", ""])
    for item in result.calendar:
        lines.append(f"- Day {item.day}: {item.suggested_title} | {item.format} | {item.objective}")

    lines.extend(["", "## 单条内容执行卡", ""])
    for item in result.execution_briefs:
        lines.append(f"### {item.topic_id}")
        lines.append(f"- 开头钩子：{item.opening_hook}")
        lines.append(f"- 标题备选：{' / '.join(item.title_options)}")
        lines.append(f"- 封面方向：{item.cover_direction}")
        lines.append(f"- 内容结构：{' -> '.join(item.structure)}")
        refs = ", ".join(item.benchmark_references) if item.benchmark_references else "暂无"
        lines.append(f"- 对标引用：{refs}")
        lines.append(f"- 避免照抄：{item.avoid_copying}")
        lines.append("")

    lines.extend(_render_cover_recommendations(result))
    lines.extend(_render_topic_cover_plans(result))
    lines.extend(_render_multimodal_evidence(result.evidence))
    lines.extend(_render_generation_assets(result.evidence))

    if result.warnings:
        lines.extend(["## 风险与缺口", ""])
        lines.extend([f"- {warning}" for warning in result.warnings])

    return "\n".join(lines).strip() + "\n"


def _render_cover_recommendations(result: ContentDecisionResult) -> list[str]:
    if not result.cover_recommendations:
        return []

    lines = ["## 封面范式模板库", ""]
    for recommendation in result.cover_recommendations:
        lines.append(f"### {recommendation.pillar}")
        for template in recommendation.recommended_templates:
            lines.append(f"- 模板名：{template.get('template_name', '')}")
            lines.append(f"- 文案 pattern：{template.get('copywriting_pattern', '')}")
            lines.append(f"- 图片 prompt pattern：{template.get('image_prompt_template', '')}")
            lines.append(f"- 排版：{template.get('layout_guidance', '')}")
            lines.append(f"- Negative prompt：{template.get('negative_prompt', '')}")
            lines.append(f"- 弱关联/非因果提示：{template.get('weak_association_hint', '弱关联参考，不做因果判断。')}")
        lines.append("")
    return lines


def _render_topic_cover_plans(result: ContentDecisionResult) -> list[str]:
    if not result.cover_production_plans:
        return []

    lines = ["## 单条选题封面生产方案", ""]
    for plan in result.cover_production_plans:
        lines.append(f"### {plan.topic_id}")
        lines.append(f"- selected template：{plan.selected_cover_template}")
        lines.append(f"- cover_copy：{plan.cover_copy}")
        lines.append(f"- image_generation_prompt：{plan.image_generation_prompt}")
        lines.append(f"- layout：{plan.layout}")
        lines.append(f"- negative_prompt：{plan.negative_prompt}")
        lines.append("- 弱关联/非因果提示：弱关联参考，不做因果判断。")
        notes = "；".join(plan.adaptation_notes) if plan.adaptation_notes else "暂无"
        lines.append(f"- adaptation_notes：{notes}")
        lines.append("")
    return lines


def _render_multimodal_evidence(evidence_items: list[BenchmarkEvidenceItem]) -> list[str]:
    """多模态对标洞察 — one compact line per content item with multimodal data."""
    lines: list[str] = []
    used = 0
    for item in evidence_items:
        data = getattr(item, "multimodal_evidence", {}) or {}
        if not data:
            continue
        if used == 0:
            lines.extend(["## 多模态对标洞察", ""])
        used += 1
        cover = data.get("cover_style", {})
        video = data.get("video_structure", {})
        audio = data.get("audio_style", {})
        lines.append(
            f"- `{item.content_id}`：封面 `{cover.get('composition', '未识别')}`；"
            f"开头 `{video.get('opening_3s', '未识别')}`；"
            f"音频 `{audio.get('tempo', '未识别')}`。"
        )
    if used == 0:
        return []
    lines.append("")
    return lines


def _render_generation_assets(evidence_items: list[BenchmarkEvidenceItem]) -> list[str]:
    """视频生成资产包 — copy-pasteable prompts for external video/cover/voice/BGM tools."""
    lines: list[str] = []
    used = 0
    for item in evidence_items:
        data = getattr(item, "multimodal_evidence", {}) or {}
        assets = data.get("generation_assets") or {}
        if not assets:
            continue
        if used == 0:
            lines.extend(["## 视频生成资产包", ""])
        used += 1
        lines.append(f"### 参考内容 `{item.content_id}`")
        lines.append("")
        lines.append("**分镜 Prompt**")
        shots = assets.get("shot_storyboard", []) or []
        if not shots:
            lines.append("- （无分镜）")
        for shot in shots:
            lines.append(
                f"- {shot.get('time_range', '')}：{shot.get('visual_prompt', '')}；"
                f"镜头：{shot.get('camera_prompt', '')}；动作：{shot.get('action_prompt', '')}"
            )
        lines.append("")
        lines.append(f"**人物/出镜人 Prompt：** {assets.get('character_prompt', '')}")
        lines.append(f"**BGM Prompt：** {assets.get('bgm_prompt', '')}")
        lines.append(f"**Voice Prompt：** {assets.get('voice_prompt', '')}")
        lines.append(f"**Cover Prompt：** {assets.get('cover_prompt', '')}")
        lines.append(f"**Video Prompt：** {assets.get('video_generation_prompt', '')}")
        lines.append(f"**Negative Prompt：** {assets.get('negative_prompt', '')}")
        for note in assets.get("adaptation_notes", []) or []:
            lines.append(f"- 改编边界：{note}")
        lines.append("")
    return lines
