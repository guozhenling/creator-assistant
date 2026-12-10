"""Multimodal cover paradigm page: ``/cover-paradigms/view``."""

from __future__ import annotations

from html import escape

from creator_assistant.api.ui.formatters import platform_label
from creator_assistant.api.ui.layout import render_app_shell


def _depth_summary(data: dict) -> str:
    depth = data.get("analysis_depth") or {}
    return (
        f"请求 {int(depth.get('requested_items') or 0)} · "
        f"已分析 {int(depth.get('analyzed_items') or 0)} · "
        f"失败 {int(depth.get('failed_items') or 0)}"
    )


def _template_name(template: dict, index: int) -> str:
    return str(template.get("template_name") or template.get("name") or f"模板 {index + 1}")


def _production_recipe(template: dict) -> dict:
    recipe = template.get("production_recipe")
    if isinstance(recipe, dict):
        return recipe
    assets = template.get("production_assets")
    if isinstance(assets, dict):
        return assets
    return {}


def _render_template(template: dict, index: int) -> str:
    recipe = _production_recipe(template)
    samples = template.get("representative_samples") or []
    sample_items = "".join(
        f"<li>{escape(str(sample.get('title') or sample.get('content_id') or sample))}</li>"
        for sample in samples
        if isinstance(sample, dict)
    )
    if not sample_items and samples:
        sample_items = "".join(f"<li>{escape(str(sample))}</li>" for sample in samples)

    cover_prompt = str(
        recipe.get("image_prompt_template")
        or recipe.get("cover_prompt")
        or recipe.get("image_generation_prompt")
        or template.get("image_prompt_template")
        or template.get("cover_prompt")
        or template.get("image_generation_prompt")
        or ""
    )
    negative_prompt = str(recipe.get("negative_prompt") or template.get("negative_prompt") or "")
    return (
        '<details class="prompt-block" open>'
        f"<summary><strong>{escape(_template_name(template, index))}</strong></summary>"
        f'<p class="muted">{escape(str(template.get("template_formula") or template.get("composition_rule") or ""))}</p>'
        f"<p><strong>生产配方：</strong>{escape(str(template.get('production_recipe') or template.get('template_formula') or ''))}</p>"
        f"<p><strong>封面 Prompt：</strong></p><pre>{escape(cover_prompt or '暂无')}</pre>"
        f"<p><strong>反向约束：</strong></p><pre>{escape(negative_prompt or '暂无')}</pre>"
        f"<p><strong>代表样本：</strong></p><ul>{sample_items or '<li>暂无</li>'}</ul>"
        "</details>"
    )


def _render_paradigm(row: dict) -> str:
    data = row.get("paradigm_data") or {}
    templates = data.get("template_library") or []
    risks = data.get("risks") or []
    risk_html = "".join(f"<li>{escape(str(item))}</li>" for item in risks)
    template_html = "".join(_render_template(template, index) for index, template in enumerate(templates))
    empty_templates = '<p class="muted">暂无可用模板。</p>'
    default_risk = "<li>互动指标仅作相关性参考，不代表封面因果贡献。</li>"
    return (
        '<section class="panel">'
        f"<h2>{escape(platform_label(str(row.get('platform') or '')))} · {escape(str(row.get('creator_id') or ''))}</h2>"
        f'<p class="muted">范围：{escape(str(data.get("scope") or row.get("scope") or "account"))} · '
        f"{escape(_depth_summary(data))} · 模板 {len(templates)}</p>"
        f"<p>{escape(str(data.get('account_style_summary') or data.get('vertical_style_summary') or ''))}</p>"
        "<h3>模板库</h3>"
        f"{template_html or empty_templates}"
        "<h3>风险提示</h3>"
        f"<ul>{risk_html or default_risk}</ul>"
        "</section>"
    )


def render_cover_paradigms_page(payload: dict) -> str:
    rows = payload.get("paradigms") or []
    body = (
        '<section class="panel"><h2>多模态封面范式</h2>'
        '<p class="muted">这里展示多模态模型沉淀的账号级/垂类级封面模板库、成功失败样本数和可用于图片生成的封面 Prompt。</p>'
        '<div class="submit-row"><a class="btn ghost" href="/analysis/view">返回分析工作台</a></div>'
        "</section>"
        + (
            "".join(_render_paradigm(row) for row in rows)
            if rows
            else '<section class="empty-state"><h2>暂无封面范式</h2><p class="muted">请先在分析工作台运行封面范式分析。</p></section>'
        )
    )
    return render_app_shell(
        active="analysis",
        title="多模态封面范式",
        subtitle="查看封面模板库、代表样本与封面生产提示词。",
        body_html=body,
        payload=payload,
    )
