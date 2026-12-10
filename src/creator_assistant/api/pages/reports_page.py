"""Reports center page: ``/reports/view``."""

from datetime import datetime
from html import escape
from urllib.parse import quote

from creator_assistant.api.ui.layout import render_app_shell
from creator_assistant.api.ui.tables import render_data_table


def _format_generated_at(value: object) -> str:
    try:
        return datetime.fromtimestamp(float(value)).strftime("%Y-%m-%d %H:%M")
    except (TypeError, ValueError, OSError):
        return ""


def _report_rows(reports: list[dict]) -> list[dict]:
    rows: list[dict] = []
    for r in reports:
        name = r.get("name", "")
        encoded_name = quote(str(name))
        escaped_name = escape(str(name), quote=True)
        delete_url = f"/reports/{encoded_name}"
        size = int(r.get("size_bytes") or 0)
        rows.append(
            {
                "title": r.get("title") or name,
                "name": name,
                "type": r.get("report_type_label") or "报告",
                "generated_at": _format_generated_at(r.get("generated_at")),
                "size": f"{size // 1024} KB" if size >= 1024 else f"{size} B",
                "action": (
                    '<div class="submit-row">'
                    f'<a class="btn ghost" href="/reports/{encoded_name}">查看</a>'
                    f'<a class="btn ghost" href="/reports/{encoded_name}/download">下载</a>'
                    '<button type="button" class="btn ghost" data-report-delete '
                    f'data-report-name="{escaped_name}" data-report-delete-url="{delete_url}">删除</button>'
                    "</div>"
                ),
            }
        )
    return rows


def _pagination(payload: dict) -> str:
    page = payload.get("reports_pagination") or {}
    total = int(page.get("total") or 0)
    limit = max(1, int(page.get("limit") or 10))
    offset = max(0, int(page.get("offset") or 0))
    current_page = offset // limit + 1
    page_count = max(1, (total + limit - 1) // limit)
    prev_offset = max(0, offset - limit)
    next_offset = offset + limit
    prev = (
        f'<a class="btn ghost" href="/reports/view?limit={limit}&offset={prev_offset}">上一页</a>'
        if page.get("has_prev")
        else '<span class="btn ghost" aria-disabled="true">上一页</span>'
    )
    next_link = (
        f'<a class="btn ghost" href="/reports/view?limit={limit}&offset={next_offset}">下一页</a>'
        if page.get("has_next")
        else '<span class="btn ghost" aria-disabled="true">下一页</span>'
    )
    return (
        '<div class="submit-row" style="margin-top:14px">'
        f'<span class="muted">第 {current_page} 页 / 共 {page_count} 页 · 共 {total} 份报告</span>'
        f"{prev}{next_link}"
        "</div>"
    )


def render_reports_page(payload: dict) -> str:
    reports = payload.get("reports", [])
    body = (
        '<section class="panel"><h2>报告中心</h2>'
        + render_data_table(
            columns=[
                ("title", "标题"),
                ("name", "文件名"),
                ("type", "类型"),
                ("generated_at", "生成时间"),
                ("size", "大小"),
                ("action", "操作"),
            ],
            rows=_report_rows(reports),
            empty_title="暂无报告",
            empty_body="运行任务后，报告会出现在这里。",
        )
        + _pagination(payload)
        + "</section>"
    )
    return render_app_shell(
        active="reports",
        title="报告中心",
        subtitle="查看、预览和下载历史报告。",
        body_html=body,
        payload=payload,
    )
