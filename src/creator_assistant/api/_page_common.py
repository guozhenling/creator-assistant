"""Shared rendering primitives for the server-rendered detail pages (P1).

The homepage (``dashboard_page.py``) keeps its own single-file CSS/JS. The new
detail pages (creator / content-item / content-decision / paradigm) share this
module so they get a consistent palette, a common <head> (Chart.js + marked via
CDN, graceful degradation if blocked), a top nav bar, and a ``makeChart`` helper
that no-ops when ``window.Chart`` is undefined.

No build system: everything is inline HTML/CSS/JS assembled by ``render_detail_page``.
"""

from html import escape

# Same palette as the homepage so detail pages feel like the same app.
_DETAIL_CSS = """
  :root {
    --bg: #f4efe6;
    --ink: #14213d;
    --accent: #c44900;
    --accent-soft: #ffd6bf;
    --card: rgba(255, 252, 247, 0.82);
    --line: rgba(20, 33, 61, 0.12);
    --shadow: 0 24px 60px rgba(20, 33, 61, 0.12);
    --ok: #1b7f4b;
    --warn: #b8860b;
    --err: #b3261e;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; min-height: 100vh;
    font-family: "Avenir Next", "Segoe UI", sans-serif; color: var(--ink);
    background:
      radial-gradient(circle at top left, rgba(196, 73, 0, 0.18), transparent 26%),
      radial-gradient(circle at right 20%, rgba(20, 33, 61, 0.12), transparent 24%),
      linear-gradient(160deg, #f8f3eb 0%, var(--bg) 100%);
  }
  .shell { max-width: 1080px; margin: 0 auto; padding: 20px 20px 56px; }
  nav.topnav { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 18px; }
  nav.topnav a {
    text-decoration: none; font-size: 13px; font-weight: 600;
    padding: 8px 14px; border-radius: 999px; color: var(--ink);
    background: rgba(255,255,255,0.7); border: 1px solid var(--line);
  }
  nav.topnav a.active { background: linear-gradient(135deg, var(--accent), #e36414); color: #fff; border-color: transparent; }
  .hero { padding: 22px 28px; border-radius: 20px; color: #fff8f0;
    background: linear-gradient(135deg, rgba(20,33,61,0.96), rgba(29,53,87,0.88)); box-shadow: var(--shadow); }
  .hero h1 { margin: 0; font-size: clamp(22px, 3vw, 34px); line-height: 1.05; }
  .hero .eyebrow { margin: 0 0 8px; letter-spacing: 0.16em; text-transform: uppercase; font-size: 11px; color: #ffd6bf; }
  .hero p { margin: 12px 0 0; font-size: 14px; line-height: 1.6; max-width: 760px; }
  .hero .meta-row { margin-top: 12px; display: flex; gap: 14px; flex-wrap: wrap; font-size: 13px; color: #ffd6bf; }
  .hero a { color: #fff8f0; }
  .grid { display: grid; gap: 16px; margin-top: 18px; }
  .grid.cols-2 { grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); }
  .panel { padding: 18px 20px; border-radius: 18px; background: var(--card); border: 1px solid var(--line); box-shadow: var(--shadow); }
  .panel h2 { margin: 0 0 12px; font-size: 16px; }
  .kv { display: grid; grid-template-columns: 110px 1fr; gap: 6px 12px; font-size: 13px; }
  .kv .k { color: rgba(20,33,61,0.6); }
  .kv .v { font-weight: 600; word-break: break-word; }
  table.data { width: 100%; border-collapse: collapse; font-size: 13px; }
  table.data th, table.data td { text-align: left; padding: 8px 10px; border-top: 1px solid var(--line); vertical-align: top; }
  table.data th { font-size: 11px; text-transform: uppercase; letter-spacing: 0.08em; color: rgba(20,33,61,0.6); border-top: 0; }
  table.data tr:first-child td { border-top: 0; }
  .row-link { text-decoration: none; color: var(--ink); font-weight: 600; }
  .row-link:hover { color: var(--accent); }
  ul.plain { list-style: none; margin: 0; padding: 0; }
  ul.plain li { padding: 8px 0; border-top: 1px solid var(--line); }
  ul.plain li:first-child { border-top: 0; }
  .chip { display: inline-block; padding: 3px 10px; border-radius: 999px; font-size: 12px; font-weight: 600; background: rgba(20,33,61,0.08); margin: 0 6px 6px 0; }
  .chip.acc { background: var(--accent-soft); color: var(--accent); }
  .btn { appearance: none; border: 0; border-radius: 999px; padding: 9px 16px; cursor: pointer; font-weight: 700; font-size: 13px;
    background: linear-gradient(135deg, var(--accent), #e36414); color: #fff; text-decoration: none; display: inline-block; }
  .btn.ghost { background: rgba(255,255,255,0.7); color: var(--ink); border: 1px solid var(--line); }
  .btn:disabled { opacity: 0.6; cursor: not-allowed; }
  .chart-wrap { position: relative; min-height: 160px; }
  .chart-note { font-size: 12px; color: rgba(20,33,61,0.55); }
  .bar-row { display: grid; grid-template-columns: 150px 1fr 48px; gap: 8px; align-items: center; margin: 6px 0; font-size: 12px; }
  .bar-track { height: 12px; border-radius: 999px; background: rgba(20,33,61,0.08); overflow: hidden; }
  .bar-fill { height: 100%; border-radius: 999px; background: linear-gradient(90deg, var(--accent), #e36414); }
  .cal-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 8px; }
  .cal-cell { padding: 8px 10px; border-radius: 10px; border: 1px solid var(--line); background: rgba(255,255,255,0.6); font-size: 12px; }
  .cal-cell .day { font-weight: 700; font-size: 11px; color: rgba(20,33,61,0.6); }
  .cal-cell .obj { display: inline-block; margin-top: 4px; padding: 2px 8px; border-radius: 999px; font-size: 10px; font-weight: 700; }
  .obj-test { background: rgba(38,132,255,0.16); color: #1d4ed8; }
  .obj-amplify { background: rgba(27,127,75,0.16); color: var(--ok); }
  .obj-differentiate { background: rgba(196,73,0,0.16); color: var(--accent); }
  .obj-stabilize { background: rgba(20,33,61,0.10); color: rgba(20,33,61,0.7); }
  details.acc { border: 1px solid var(--line); border-radius: 12px; padding: 10px 14px; margin: 8px 0; background: rgba(255,255,255,0.6); }
  details.acc[open] { background: rgba(255,255,255,0.85); }
  details.acc summary { cursor: pointer; font-weight: 600; font-size: 14px; }
  details.acc .body { margin-top: 10px; font-size: 13px; line-height: 1.6; }
  .swatch { display: inline-block; width: 16px; height: 16px; border-radius: 4px; border: 1px solid var(--line); vertical-align: middle; }
  .copy-btn { appearance: none; border: 1px solid var(--line); background: rgba(255,255,255,0.7); border-radius: 8px; padding: 2px 8px; font-size: 11px; cursor: pointer; color: var(--ink); }
  .muted { color: rgba(20,33,61,0.6); font-size: 13px; }
  .error-box { padding: 12px 14px; border-radius: 12px; background: rgba(179,38,30,0.08); color: var(--err); font-size: 13px; }
  .empty { color: rgba(20,33,61,0.55); font-size: 13px; padding: 8px 0; }
  form.inline { display: grid; gap: 10px; }
  label { display: grid; gap: 5px; font-size: 13px; font-weight: 600; }
  input, select { width: 100%; padding: 10px 12px; border-radius: 12px; border: 1px solid rgba(20, 33, 61, 0.16); background: rgba(255,255,255,0.95); color: var(--ink); }
  .footer-note { margin-top: 22px; font-size: 12px; color: rgba(20,33,61,0.55); }
  code { background: rgba(20,33,61,0.08); padding: 1px 6px; border-radius: 6px; }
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


def nav_html(active: str = "") -> str:
    """Top nav shared across all pages. ``active`` highlights the current section."""
    items = [
        ("home", "首页", "/"),
        ("decisions", "内容决策", "/content-decisions/view"),
        ("paradigms", "范式分析", "/paradigms/view"),
    ]
    links = []
    for key, label, href in items:
        cls = ' class="active"' if key == active else ""
        links.append(f'<a href="{href}"{cls}>{escape(label)}</a>')
    return f'<nav class="topnav">{"".join(links)}</nav>'


def render_detail_page(
    *,
    title: str,
    active: str = "",
    body_html: str,
    extra_js: str = "",
) -> str:
    """Assemble a full HTML document for a detail page.

    ``body_html`` is the page-specific markup (already escaped where needed).
    ``extra_js`` is appended after the shared helpers and may use makeChart/fetchJSON.
    """
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>{escape(title)}</title>
    <style>{_DETAIL_CSS}</style>
{_CHART_HEAD}
  </head>
  <body>
    <main class="shell">
      {nav_html(active)}
      {body_html}
    </main>
    <script>{_SHARED_JS}</script>
    <script>{extra_js}</script>
  </body>
</html>"""
