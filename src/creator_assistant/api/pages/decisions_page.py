"""New-account decision workspace page: ``/content-decisions/view`` (redesigned).

Phase 1 rendered a flat list of decision runs here. Phase 2 redesigns it as
a Brief Builder workspace: the form to generate a new decision (posting to
the existing ``/workbench/tasks/content-decision`` task via the shared
``data-task-form`` hook) plus the recent-runs table. The structured detail
(opportunities / calendar / execution briefs / report download) still lives
on ``/content-decisions/{run_id}/view`` via ``detail_pages``.
"""

from html import escape

from creator_assistant.api.ui.components import (
    render_account_picker,
    render_benchmark_group_picker,
    render_platform_choices,
)
from creator_assistant.api.ui.layout import render_app_shell


def _brief_form(default_report_dir: str) -> str:
    return (
        '<section class="panel" id="new-plan"><h2>新账号策略生成器</h2>'
        '<p class="muted">基于已导入/采集的对标账号数据，为新账号生成选题机会池、30天内容日历和单条执行卡。可叠加 LLM 打磨与多模态证据。</p>'
        '<form class="inline task-form" data-task-form data-endpoint="/workbench/tasks/content-decision">'
        '<div class="form-grid">'
        '<label>新账号名称 <input name="account_name" placeholder="例如：AI效率观察" /></label>'
        '<label>垂类 <input name="vertical" placeholder="例如：AI工具、职场成长、生活方式" /></label>'
        '<label>目标人群 <input name="target_audience" placeholder="例如：想提升效率的知识工作者" /></label>'
        '<label>内容目标 <input name="content_goal" placeholder="例如：30天验证3个选题方向" /></label>'
        '<label>账号人设/表达风格 <input name="persona" placeholder="例如：理性、短句、强信息密度" /></label>'
        '<label>生产能力 <input name="production_capacity" value="每天1条短视频" /></label>'
        '<label>排除话题（逗号分隔）<input name="excluded_topics" value="带货,直播,GMV" /></label>'
        f'<label>报告输出目录 <input name="report_dir" value="{escape(default_report_dir)}" /></label>'
        "</div>"
        + render_platform_choices(name="platforms", values=["douyin", "xiaohongshu", "youtube"])
        + '<div class="form-grid">'
        + render_account_picker(name="benchmark_creator_ids", mode="multiple", label="选择对标账号")
        + render_benchmark_group_picker(name="benchmark_group_ids", mode="multiple", label="选择对标分组")
        + "</div>"
        '<label class="checkbox-row"><input type="checkbox" name="enhance" checked /> <span>用 LLM 打磨定位总结与标题（失败自动回退模板）</span></label>'
        '<div class="field-error" data-field-error></div>'
        '<div class="submit-row"><button type="submit" class="primary btn" data-submit>生成新账号决策</button>'
        '<span class="status-badge" data-status-badge>空闲</span></div>'
        "</form></section>"
    )


def _runs_section() -> str:
    # The runs table is loaded client-side from /content-decisions (existing JSON
    # endpoint) so this page stays cheap to render. Each row links to the
    # structured detail page.
    return (
        '<section class="panel" style="padding:0">'
        '<header style="display:flex;justify-content:space-between;align-items:flex-start;gap:16px;flex-wrap:wrap;padding:16px 24px;border-bottom:1px solid var(--border)">'
        '<div><h2 style="margin:0">结果视图 · 最近决策</h2>'
        '<p class="muted" style="margin:2px 0 0">机会评分 / 30 天日历 / 执行方案 / 证据 / 视频资产包 —— 点击查看结构化详情与下载报告。</p></div>'
        '<a class="btn primary" href="#new-plan">新建计划</a></header>'
        '<div class="table-wrap"><table class="data-table" id="runs-table">'
        "<thead><tr><th>账号</th><th>垂类</th><th>平台</th><th>生成时间</th><th>增强</th><th></th></tr></thead>"
        '<tbody id="runs-tbody"><tr><td colspan="6" class="muted">加载中…</td></tr></tbody>'
        "</table></div>"
        '<div class="submit-row" style="padding:12px 24px;border-top:1px solid var(--border)"><button type="button" class="btn ghost sm" id="load-more" data-offset="0">加载更多</button></div>'
        "</section>"
    )


_RUNS_JS = r"""
(function () {
  function esc(s){ return String(s==null?"":s).replace(/[&<>"']/g, function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c];}); }
  function enc(s){ return encodeURIComponent(String(s==null?"":s)); }
  var PLATFORMS = { douyin: "抖音", xiaohongshu: "小红书", youtube: "YouTube" };
  function load(off){
    return fetch("/content-decisions?limit=20&offset=" + off).then(function(r){ return r.json(); }).then(function(d){
      var tbody = document.getElementById("runs-tbody");
      if(off === 0) tbody.innerHTML = "";
      var runs = d.runs || [];
      if(!runs.length && off === 0){
        tbody.innerHTML = '<tr><td colspan="6" class="muted">还没有决策记录，先用下方表单生成一份。</td></tr>';
        return;
      }
      runs.forEach(function(r){
        var tr = document.createElement("tr");
        var when = r.generated_at ? (window.formatRelativeTime ? window.formatRelativeTime(r.generated_at) : r.generated_at) : "—";
        tr.innerHTML = '<td><a class="row-link" href="/content-decisions/' + enc(r.run_id) + '/view">' + esc(r.account_name || "—") + '</a></td>'
          + '<td>' + esc(r.vertical || "—") + '</td>'
          + '<td>' + (r.platforms || []).map(function(p){ return esc(PLATFORMS[p] || p); }).join(" · ") + '</td>'
          + '<td title="' + esc(r.generated_at || "") + '" style="white-space:nowrap">' + esc(when) + '</td>'
          + '<td>' + (r.enhanced ? '<span class="status-chip succeeded">LLM</span>' : '<span class="status-chip">模板</span>') + '</td>'
          + '<td><a class="btn ghost sm" href="/content-decisions/' + enc(r.run_id) + '/view">查看</a></td>';
        tbody.appendChild(tr);
      });
    });
  }
  load(0).catch(function(e){
    document.getElementById("runs-tbody").innerHTML = '<tr><td colspan="6" class="muted">加载失败：' + esc(e.message) + '</td></tr>';
  });
  var btn = document.getElementById("load-more");
  if(btn){
    btn.addEventListener("click", function(){
      var off = parseInt(btn.dataset.offset || "0", 10) + 20;
      load(off).then(function(){ btn.dataset.offset = String(off); });
    });
  }
})();
"""


def render_decisions_page(payload: dict) -> str:
    default_report_dir = str(payload.get("default_report_dir") or "")
    body = _runs_section() + _brief_form(default_report_dir)
    return render_app_shell(
        active="decisions",
        title="新账号决策",
        subtitle="把对标证据转成定位、选题、日历、执行方案和视频资产包。",
        body_html=body,
        payload=payload,
        extra_js=_RUNS_JS,
    )
