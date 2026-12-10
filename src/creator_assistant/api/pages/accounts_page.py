"""Accounts & content page: ``/accounts/view``.

Owns the account/content inventory tables plus the two real ingestion forms
(manual collect + JSON upload). The forms declare
``data-task-form data-endpoint`` so the shared state machine in
``ui/scripts.py`` picks them up — daily-job/manual-collect/content-decision/
multimodal handlers are all in the shared JS, so no page-specific JS is
needed here except the JSON-upload handler (which posts multipart, not JSON).
"""

from html import escape

from creator_assistant.api.ui.formatters import platform_label
from creator_assistant.api.ui.layout import render_app_shell
from creator_assistant.api.ui.tables import render_chips, render_data_table


def _account_rows(creators: list[dict]) -> list[dict]:
    rows: list[dict] = []
    for c in creators:
        rows.append(
            {
                "platform": platform_label(str(c.get("platform", ""))),
                "account": c.get("nickname") or "(未命名)",
                "creator_id": c.get("creator_id", ""),
                "link": '<a class="row-link" href="/creators/{platform}/{creator_id}/view">查看</a>'.format(
                    platform=escape(str(c.get("platform", ""))),
                    creator_id=escape(str(c.get("creator_id", ""))),
                ),
            }
        )
    return rows


def _content_rows(content_items: list[dict]) -> list[dict]:
    rows: list[dict] = []
    for it in content_items:
        title = it.get("title") or "(无标题)"
        rows.append(
            {
                "platform": it.get("platform", ""),
                "content_id": it.get("content_id", ""),
                "title": title,
                "link": '<a class="row-link" href="/content-items/{platform}/{content_id}/view">查看</a>'.format(
                    platform=escape(str(it.get("platform", ""))),
                    content_id=escape(str(it.get("content_id", ""))),
                ),
            }
        )
    return rows


def _manual_collect_form(default_report_dir: str) -> str:
    return (
        '<section class="panel"><h2>手动采集</h2>'
        '<p class="muted">对已支持的平台执行真实采集、入库和报告导出。抖音暂不支持实时采集。</p>'
        '<form class="inline task-form" data-task-form data-endpoint="/workbench/tasks/manual-collect">'
        '<label>平台 <select name="platform">'
        '<option value="youtube">YouTube</option>'
        '<option value="xiaohongshu">小红书</option>'
        "</select></label>"
        "<label>账号标识（逗号分隔）"
        '<input name="creator_ids" placeholder="YouTube: @MrBeast / UCxxxxxxx / 频道链接；小红书: 主页链接 / 小红书号" /></label>'
        f'<label>报告输出目录 <input name="report_dir" value="{escape(default_report_dir)}" /></label>'
        '<div class="field-error" data-field-error></div>'
        '<div class="submit-row"><button type="submit" class="primary btn" data-submit>执行采集</button>'
        '<span class="status-badge" data-status-badge>空闲</span></div>'
        "</form></section>"
    )


def _json_import_form(default_report_dir: str) -> str:
    # JSON upload posts multipart (not JSON), so it does NOT use data-task-form;
    # the page-specific handler below posts FormData and keeps the result visible.
    return (
        '<section class="panel"><h2>JSON 导入</h2>'
        '<p class="muted">上传 .json 文件（油猴导出脚本或 yt-dlp 导出的 payload）直接导入，上限 50MB。'
        "导入完成后会生成中文导入报告，并在结果区提供查看和下载入口。</p>"
        '<form id="json-import-form" data-task-type="import">'
        '<label>JSON 文件 <input type="file" name="import_file" accept=".json,application/json" /></label>'
        f'<p class="hint">报告默认保存到：<span class="artifact-path">{escape(default_report_dir)}</span></p>'
        '<div class="field-error" data-field-error></div>'
        '<div class="submit-row"><button type="submit" class="primary btn" data-submit>上传并导入</button>'
        '<span class="status-badge" data-status-badge>空闲</span></div>'
        "</form></section>"
    )


_IMPORT_JS = r"""
(function () {
  function esc(s){ return String(s==null?"":s).replace(/[&<>"']/g, function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c];}); }
  const form = document.getElementById("json-import-form");
  if (!form) return;
  form.addEventListener("submit", async function (e) {
    e.preventDefault();
    const fd = new FormData(form);
    const file = fd.get("import_file");
    const errEl = form.querySelector("[data-field-error]");
    const badge = form.querySelector("[data-status-badge]");
    if (!file || !file.name) { errEl.textContent = "请选择一个 .json 文件。"; return; }
    if (!file.name.toLowerCase().endsWith(".json")) { errEl.textContent = "请上传 .json 文件。"; return; }
    errEl.textContent = "";
    badge.textContent = "上传中"; badge.className = "status-badge is-running";
    const body = new FormData(); body.append("file", file);
    if (fd.get("report_dir")) body.append("report_dir", String(fd.get("report_dir")).trim());
    try {
      const res = await fetch("/imports/json/upload", { method: "POST", body: body });
      const data = await res.json();
      if (!res.ok) {
        badge.textContent = "失败"; badge.className = "status-badge is-failed";
        errEl.textContent = data.detail || ("上传失败：" + res.status);
        return;
      }
      badge.textContent = "已导入"; badge.className = "status-badge is-succeeded";
      const persisted = data.persisted || {};
      // Keep the result visible. The user needs report actions more than an
      // immediate table refresh that hides the artifact path.
      const box = document.querySelector("[data-result-box]");
      if (box) {
        const artifact = data.report_artifact || "";
        const reportName = artifact.split("/").pop();
        const reportUrl = reportName ? "/reports/" + encodeURIComponent(reportName) : "";
        const downloadUrl = reportName ? reportUrl + "/download" : "";
        box.innerHTML = '<h3>导入完成</h3>' +
          '<p class="artifact-path">报告：' + esc(reportName || artifact || "—") + "</p>" +
          '<div class="hint" style="margin-top:8px">入库：创作者 ' + (persisted.creators ?? 0) +
          " · 内容 " + (persisted.content_items ?? 0) + " · 信号 " + (persisted.signal_events ?? 0) + "</div>" +
          '<div class="action-row" style="margin-top:12px">' +
          (reportUrl ? '<a class="btn" href="' + reportUrl + '" target="_blank" rel="noreferrer">查看报告</a>' : "") +
          (downloadUrl ? '<a class="btn" href="' + downloadUrl + '">下载报告</a>' : "") +
          '<a class="btn" href="/reports/view">去报告中心</a>' +
          '<a class="btn" href="/content-decisions/view">继续做新账号决策</a>' +
          "</div>";
      }
    } catch (err) {
      badge.textContent = "失败"; badge.className = "status-badge is-failed";
      errEl.textContent = "网络错误：" + String(err);
    }
  });
})();
"""


def render_accounts_page(payload: dict) -> str:
    default_report_dir = str(payload.get("default_report_dir") or "")
    creators = payload.get("creators", [])
    content_items = payload.get("content_items", [])

    controls = (
        '<section class="grid-2">'
        + _manual_collect_form(default_report_dir)
        + _json_import_form(default_report_dir)
        + "</section>"
    )
    completeness = (
        '<section class="panel"><h2>数据完整度</h2><p class="muted">每条内容可具备的维度，后续按需扩展。</p>'
        + render_chips(["有标题", "有封面", "有视频", "有指标", "已多模态分析", "可生成资产包"])
        + "</section>"
    )
    accounts = (
        '<section class="panel"><h2>账号库</h2>'
        + render_data_table(
            columns=[
                ("account", "账号名称"),
                ("platform", "平台"),
                ("creator_id", "账号标识"),
                ("link", "操作"),
            ],
            rows=_account_rows(creators),
            empty_title="暂无对标账号",
            empty_body="先添加或采集一个对标账号，后续才能进行采集和分析。",
            attrs="data-account-table",
        )
        + "</section>"
    )
    contents = (
        '<section class="panel"><h2>内容库</h2>'
        + render_data_table(
            columns=[
                ("platform", "平台"),
                ("content_id", "内容 ID"),
                ("title", "标题"),
                ("link", "操作"),
            ],
            rows=_content_rows(content_items),
            empty_title="暂无内容数据",
            empty_body="账号已存在时，可以执行采集或 JSON 导入。",
            attrs="data-content-table",
        )
        + "</section>"
    )
    body = controls + completeness + accounts + contents
    return render_app_shell(
        active="accounts",
        title="账号与内容",
        subtitle="管理对标账号、内容库存和数据完整度。",
        body_html=body,
        payload=payload,
        extra_js=_IMPORT_JS,
    )
