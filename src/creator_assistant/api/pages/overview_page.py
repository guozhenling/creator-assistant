"""Overview page: the ``/`` destination in the App Shell.

Shows three metric cards, a readiness checklist (``data-readiness``) that
tracks whether the user has accounts / content / reports / model config, and
a next-best-action panel (``data-next-action``) that picks the most useful
next step based on what's missing. Both derive purely from the dashboard
payload summary — no extra queries.
"""

from html import escape

from creator_assistant.api.ui.cards import render_metric_card
from creator_assistant.api.ui.layout import render_app_shell


def _readiness_items(payload: dict) -> list[tuple[str, bool, str]]:
    summary = payload.get("summary", {})
    creators = int(summary.get("creators_count") or 0)
    content = int(summary.get("content_items_count") or 0)
    reports = int(summary.get("reports_count") or 0)
    return [
        ("已有对标账号", creators > 0, "/accounts/view"),
        ("已有内容数据", content > 0, "/accounts/view"),
        ("已有报告", reports > 0, "/reports/view"),
        ("模型配置", False, "/settings/models/view"),
        ("多模态分析", False, "/analysis/view"),
        ("新账号决策", False, "/content-decisions/view"),
    ]


def _render_readiness(payload: dict) -> str:
    items: list[str] = []
    for label, ok, href in _readiness_items(payload):
        status = "完成" if ok else "待处理"
        cls = "succeeded" if ok else ""
        items.append(
            f'<li><span class="status-chip {cls}">{escape(status)}</span> <a href="{href}">{escape(label)}</a></li>'
        )
    return (
        '<section class="panel" data-readiness><h2>系统准备度</h2>'
        '<ul style="list-style:none;margin:0;padding:0;display:grid;gap:8px">' + "".join(items) + "</ul></section>"
    )


def _render_next_action(payload: dict) -> str:
    summary = payload.get("summary", {})
    creators = int(summary.get("creators_count") or 0)
    content = int(summary.get("content_items_count") or 0)
    if creators == 0:
        title = "先添加对标账号"
        body = "添加或导入至少一个对标账号，后续才能进行分析和内容决策。"
        href = "/accounts/view"
        cta = "去添加账号"
    elif content == 0:
        title = "采集账号内容"
        body = "账号已存在，但还没有内容数据。建议先执行采集或 JSON 导入。"
        href = "/accounts/view"
        cta = "去采集 / 导入"
    else:
        title = "运行多模态分析"
        body = "已有内容数据，可以拆解封面、视频结构、BGM 和视频生成资产包。"
        href = "/analysis/view"
        cta = "去分析工作台"
    return (
        '<section class="panel" data-next-action>'
        f"<h2>{escape(title)}</h2>"
        f'<p class="muted">{escape(body)}</p>'
        f'<a class="btn primary" href="{href}">{escape(cta)}</a>'
        "</section>"
    )


def render_overview_page(payload: dict) -> str:
    summary = payload.get("summary", {})
    metrics = (
        '<section class="grid-3">'
        + render_metric_card("最近任务", summary.get("job_runs_count", 0))
        + render_metric_card("创作者", summary.get("creators_count", 0))
        + render_metric_card("内容条目", summary.get("content_items_count", 0))
        + "</section>"
    )
    quick = (
        '<section class="panel"><h2>快速入口</h2>'
        '<div class="submit-row">'
        '<a class="btn primary" href="/accounts/view">添加对标账号</a>'
        '<a class="btn ghost" href="/analysis/view">运行多模态分析</a>'
        '<a class="btn ghost" href="/content-decisions/view">创建新账号决策</a>'
        '<a class="btn ghost" href="/video-assets/view">视频资产包</a>'
        "</div></section>"
    )
    body = (
        metrics
        + '<section class="grid-2">'
        + _render_readiness(payload)
        + _render_next_action(payload)
        + "</section>"
        + quick
    )
    return render_app_shell(
        active="overview",
        title="内容情报工作台",
        subtitle="按流程推进：账号与内容、分析工作台、新账号决策、视频资产包。",
        body_html=body,
        payload=payload,
    )
