"""Shared rendering primitives for the server-rendered detail pages (P1).

The detail pages (creator / content-item / content-decision / paradigm) render
inside the same app shell as every other page (sidebar, Workbench UI styles,
EN/中文 switch). This module adds their component styles, Chart.js + marked via
CDN (graceful degradation if blocked) and a ``makeChart`` helper that no-ops
when ``window.Chart`` is undefined.

No build system: everything is inline HTML/CSS/JS assembled by ``render_detail_page``.
"""

from creator_assistant.api.ui.layout import render_app_shell

# Detail-page components on top of the shared Workbench UI stylesheet
# (``ui/styles.py``): the hero is a light page header, calendars and bars use
# the brand and status tokens.
_DETAIL_CSS = """
  .hero { display: grid; gap: 4px; }
  .hero h1 { margin: 0; font: 600 28px/34px var(--font-sans); letter-spacing: -0.01em; }
  .hero .eyebrow { margin: 0; font: 500 12px/16px var(--font-sans); color: var(--ink-subtle); }
  .hero p { margin: 4px 0 0; max-width: 760px; color: var(--ink-muted); }
  .hero .meta-row { margin-top: 8px; display: flex; gap: 16px; flex-wrap: wrap; font-size: 12px; color: var(--ink-subtle); }
  .hero a { color: var(--brand); }
  .grid { display: grid; gap: 16px; margin-top: 24px; }
  .grid.cols-2 { grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); }
  .kv { display: grid; grid-template-columns: 120px 1fr; gap: 8px 16px; font-size: 14px; }
  .kv .k { color: var(--ink-subtle); }
  .kv .v { font-weight: 500; word-break: break-word; }
  table.data { width: 100%; border-collapse: collapse; font-size: 14px; }
  table.data th { text-align: left; padding: 8px 12px; background: var(--surface-sunken); font: 500 12px/16px var(--font-sans); color: var(--ink-subtle); border-bottom: 1px solid var(--border); white-space: nowrap; }
  table.data td { padding: 12px; border-bottom: 1px solid var(--border); color: var(--ink-muted); vertical-align: top; }
  table.data tr:last-child td { border-bottom: 0; }
  ul.plain { list-style: none; margin: 0; padding: 0; }
  ul.plain li { padding: 8px 0; border-top: 1px solid var(--border); }
  ul.plain li:first-child { border-top: 0; }
  .chip { margin: 0 6px 6px 0; background: var(--neutral-soft); color: var(--ink-muted); }
  .chip.acc { background: var(--brand-soft); color: var(--brand); }
  .chart-wrap { position: relative; min-height: 160px; }
  .chart-note { font-size: 12px; color: var(--ink-subtle); }
  .bar-row { display: grid; grid-template-columns: 150px 1fr 48px; gap: 8px; align-items: center; margin: 6px 0; font-size: 12px; }
  .bar-track { height: 8px; border-radius: 4px; background: var(--surface-sunken); overflow: hidden; }
  .bar-fill { height: 100%; border-radius: 4px; background: var(--brand); }
  .cal-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 8px; }
  .cal-cell { padding: 8px 10px; border-radius: var(--radius-sm); border: 1px solid var(--border); background: var(--surface); font-size: 12px; line-height: 16px; }
  .cal-cell .day { font-weight: 500; font-size: 12px; color: var(--ink-subtle); }
  .cal-cell .obj { display: inline-block; margin-top: 4px; padding: 0 6px; border-radius: 4px; font-size: 11px; line-height: 18px; font-weight: 500; }
  .obj-test { background: var(--info-soft); color: var(--info); }
  .obj-amplify { background: var(--success-soft); color: var(--success); }
  .obj-differentiate { background: var(--brand-soft); color: var(--brand); }
  .obj-stabilize { background: var(--neutral-soft); color: var(--ink-muted); }
  details.acc { border: 1px solid var(--border); border-radius: var(--radius-sm); padding: 10px 16px; margin: 8px 0; background: var(--surface); }
  details.acc summary { font-weight: 500; font-size: 14px; }
  details.acc .body { margin-top: 10px; font-size: 14px; line-height: 22px; color: var(--ink-muted); }
  .swatch { display: inline-block; width: 16px; height: 16px; border-radius: 4px; border: 1px solid var(--border); vertical-align: middle; }
  .error-box { padding: 12px 16px; border-radius: var(--radius-sm); background: var(--danger-soft); color: var(--danger); font-size: 13px; }
  .empty { color: var(--ink-subtle); font-size: 13px; padding: 8px 0; text-align: left; border: 0; background: none; }
"""

# Chart.js v4 + marked, via CDN. If the CDN is blocked, makeChart no-ops and
# canvases stay blank — text/tables still render. No hard dependency.
_CHART_HEAD = """    <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js" onerror="window.__chartBlocked=true"></script>
    <script src="https://cdn.jsdelivr.net/npm/marked@12.0.2/marked.min.js" onerror="window.__markedBlocked=true"></script>"""

# Shared client-side helpers: fetchJSON, escapeHtml, makeChart (graceful degrade),
# copy-to-clipboard. Plain string — no f-string braces to escape.
_SHARED_JS = r"""
  function escapeHtml(s){return String(s==null?"":s).replace(/[&<>"']/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]});}
  async function fetchJSON(url){
    const r = await fetch(url);
    if(!r.ok){ const t = await r.text(); throw new Error(r.status+" "+t); }
    return r.json();
  }
  // makeChart: builds a Chart.js chart if the CDN loaded, else shows a note.
  // Returns the Chart instance or null.
  function makeChart(canvasId, type, labels, datasets, options){
    const canvas = document.getElementById(canvasId);
    if(!canvas) return null;
    if(typeof window.Chart === "undefined"){
      const note = document.createElement("p");
      note.className = "chart-note";
      note.textContent = "图表未能加载（Chart.js CDN 不可达），数据见上方表格。";
      canvas.parentNode.replaceChild(note, canvas);
      return null;
    }
    return new Chart(canvas.getContext("2d"), {
      type: type,
      data: { labels: labels, datasets: datasets },
      options: Object.assign({ responsive: true, maintainAspectRatio: false }, options || {})
    });
  }
  function copyText(text, btn){
    navigator.clipboard.writeText(text).then(function(){
      if(btn){ const t=btn.textContent; btn.textContent="已复制"; setTimeout(function(){btn.textContent=t;},1200); }
    });
  }
"""


# Detail pages highlight the sidebar section they belong to.
_ACTIVE_SECTION = {"home": "accounts", "decisions": "decisions", "paradigms": "analysis"}


def render_detail_page(
    *,
    title: str,
    active: str = "",
    body_html: str,
    extra_js: str = "",
) -> str:
    """Assemble a full HTML document for a detail page inside the app shell.

    ``body_html`` is the page-specific markup (already escaped where needed).
    Its ``.hero`` block acts as the page header. ``extra_js`` is appended after
    the shared helpers and may use makeChart/fetchJSON.
    """
    body = f"<style>{_DETAIL_CSS}</style>{_CHART_HEAD}{body_html}"
    return render_app_shell(
        active=_ACTIVE_SECTION.get(active, active),
        title=title,
        body_html=body,
        task_drawer=False,
        show_header=False,
        extra_js=_SHARED_JS + extra_js,
    )
