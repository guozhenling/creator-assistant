"""Renders the workbench homepage.

Phase 1 (frontend-evolution plan, commit 98223dc) made this a single-file
server-rendered dashboard with inline CSS/JS. Phase 2 (workbench-ui-redesign)
migrates ``/`` to the new App Shell (``api/ui``): the ``/`` route now calls
``render_overview_page`` directly (see ``routes.py``). This module keeps
``render_dashboard_page`` as a thin delegate so any caller still importing it
gets the overview, plus the legacy ``_PAGE_CSS`` / ``_PAGE_JS`` / ``_PANEL_JS``
strings and ``_render_list`` / ``_render_metric_card`` helpers remain
available during the migration window (Task 9 retires them once nothing
imports them).
"""

from html import escape

from creator_assistant.api.pages.overview_page import render_overview_page

_PAGE_CSS = """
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
    margin: 0;
    min-height: 100vh;
    font-family: "Avenir Next", "Segoe UI", sans-serif;
    color: var(--ink);
    background:
      radial-gradient(circle at top left, rgba(196, 73, 0, 0.18), transparent 26%),
      radial-gradient(circle at right 20%, rgba(20, 33, 61, 0.12), transparent 24%),
      linear-gradient(160deg, #f8f3eb 0%, var(--bg) 100%);
  }
  .shell { max-width: 1180px; margin: 0 auto; padding: 28px 20px 56px; }
  .hero {
    position: relative; overflow: hidden; padding: 28px 32px;
    border-radius: 24px;
    background: linear-gradient(135deg, rgba(20,33,61,0.96), rgba(29,53,87,0.88));
    color: #fff8f0; box-shadow: var(--shadow);
  }
  .hero::after {
    content: ""; position: absolute; inset: auto -40px -40px auto;
    width: 180px; height: 180px; border-radius: 999px;
    background: radial-gradient(circle, rgba(255,214,191,0.92), rgba(255,214,191,0));
  }
  .eyebrow { margin: 0 0 10px; letter-spacing: 0.18em; text-transform: uppercase; font-size: 12px; color: #ffd6bf; }
  h1 { margin: 0; font-size: clamp(28px, 4.4vw, 48px); line-height: 0.98; }
  .hero p { max-width: 760px; margin: 14px 0 0; font-size: 15px; line-height: 1.6; }
  .metrics { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; margin: 22px 0 0; }
  .metric-card { padding: 16px; border-radius: 18px; background: rgba(255,255,255,0.08); border: 1px solid rgba(255,255,255,0.08); }
  .metric-label { margin: 0; font-size: 11px; text-transform: uppercase; letter-spacing: 0.12em; color: #ffd6bf; }
  .metric-value { margin: 8px 0 0; font-size: 30px; font-weight: 700; }

  .workbench { display: grid; grid-template-columns: minmax(320px, 1fr) minmax(0, 1.4fr); gap: 18px; margin-top: 22px; }
  @media (max-width: 860px) { .workbench { grid-template-columns: 1fr; } }
  .panel, .obs-card {
    padding: 20px; border-radius: 20px; background: var(--card);
    border: 1px solid var(--line); box-shadow: var(--shadow);
  }
  .panel h2, .obs-card h2 { margin: 0 0 14px; font-size: 17px; }

  /* task control */
  .tabs { display: flex; gap: 8px; margin-bottom: 14px; }
  .tab {
    appearance: none; border: 1px solid var(--line); background: rgba(255,255,255,0.7);
    color: var(--ink); padding: 9px 14px; border-radius: 999px; font-weight: 600; cursor: pointer; font-size: 13px;
  }
  .tab[aria-selected="true"] { background: linear-gradient(135deg, var(--accent), #e36414); color: #fff; border-color: transparent; }
  form { display: grid; gap: 11px; }
  label { display: grid; gap: 5px; font-size: 13px; font-weight: 600; }
  .checkbox-row { display: flex; gap: 8px; align-items: flex-start; }
  .checkbox-row input[type="checkbox"] {
    min-width: 20px;
    width: 20px;
    height: 20px;
    cursor: pointer;
    padding: 0;
  }
  .checkbox-row span { font-size: 13px; font-weight: 500; color: var(--ink); }
  input, select { width: 100%; padding: 11px 13px; border-radius: 12px; border: 1px solid rgba(20, 33, 61, 0.16); background: rgba(255,255,255,0.95); color: var(--ink); }
  input:disabled, select:disabled { background: rgba(20,33,61,0.06); color: rgba(20,33,61,0.5); }
  .field-error { color: var(--err); font-size: 12px; font-weight: 500; min-height: 1px; }
  .submit-row { display: flex; align-items: center; gap: 12px; }
  button.primary {
    appearance: none; border: 0; border-radius: 999px; padding: 12px 18px;
    background: linear-gradient(135deg, var(--accent), #e36414); color: #fff; font-weight: 700; cursor: pointer;
  }
  button.primary:disabled { opacity: 0.6; cursor: not-allowed; }
  .status-badge { font-size: 12px; font-weight: 600; padding: 5px 10px; border-radius: 999px; background: rgba(20,33,61,0.08); }
  .status-badge.is-running { background: var(--accent-soft); color: var(--accent); }
  .status-badge.is-succeeded { background: rgba(27,127,75,0.14); color: var(--ok); }
  .status-badge.is-failed { background: rgba(179,38,30,0.14); color: var(--err); }
  .status-badge.is-stale { background: rgba(184,134,11,0.16); color: var(--warn); }

  /* observation */
  .observation { display: grid; gap: 14px; }
  .status-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); gap: 10px; }
  .status-item { display: grid; gap: 3px; }
  .status-item .k { font-size: 11px; text-transform: uppercase; letter-spacing: 0.1em; color: rgba(20,33,61,0.6); }
  .status-item .v { font-size: 14px; font-weight: 600; }
  .obs-card.is-running { border-color: var(--accent-soft); }
  .obs-card.is-succeeded { border-color: rgba(27,127,75,0.4); }
  .obs-card.is-failed { border-color: rgba(179,38,30,0.4); }

  .event-log {
    max-height: 280px; overflow-y: auto; border-radius: 14px;
    background: rgba(20, 33, 61, 0.95); color: #f9f4ec; font-family: "SF Mono", "Menlo", monospace; font-size: 12.5px;
  }
  .event-row { display: grid; grid-template-columns: 92px 110px 70px 1fr; gap: 10px; padding: 7px 12px; border-top: 1px solid rgba(255,255,255,0.07); align-items: baseline; }
  .event-row:first-child { border-top: 0; }
  .event-row .lvl { font-size: 10px; text-transform: uppercase; letter-spacing: 0.08em; }
  .lvl-info { color: #cfe3ff; } .lvl-success { color: #8ff0b6; } .lvl-warning { color: #ffd28a; } .lvl-error { color: #ff9c8f; }
  .event-log .empty { padding: 18px; color: rgba(255,255,255,0.5); }

  .result-box { border-radius: 14px; padding: 14px 16px; background: rgba(255,255,255,0.7); border: 1px solid var(--line); }
  .result-box .artifact-path { word-break: break-all; font-family: "SF Mono", "Menlo", monospace; font-size: 13px; }
  .result-box .hint { color: rgba(20,33,61,0.6); font-size: 13px; }
  details.diag { margin-top: 10px; }
  details.diag summary { cursor: pointer; font-size: 12px; color: rgba(20,33,61,0.7); }
  details.diag pre { margin: 8px 0 0; padding: 12px; border-radius: 10px; background: rgba(20, 33, 61, 0.92); color: #f9f4ec; font-size: 11.5px; white-space: pre-wrap; word-break: break-word; }

  .context-panels { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 16px; margin-top: 22px; }
  .context-panels .panel { padding: 18px; }
  .context-panels ul { list-style: none; margin: 0; padding: 0; }
  .data-row, .empty-row { display: flex; flex-direction: column; gap: 4px; padding: 10px 0; border-top: 1px solid var(--line); }
  .data-row:first-child, .empty-row:first-child { border-top: 0; padding-top: 0; }
  .row-primary { font-weight: 600; font-size: 14px; }
  .row-secondary { font-size: 12px; color: rgba(20, 33, 61, 0.68); }
  .panel-head { display: flex; gap: 8px; align-items: center; margin-bottom: 12px; }
  .panel-head select, .panel-head button { width: auto; padding: 6px 12px; font-size: 12px; }
  button.ghost { appearance: none; border: 1px solid var(--line); background: rgba(255,255,255,0.7); color: var(--ink); border-radius: 999px; cursor: pointer; font-weight: 600; }
  button.ghost:hover { background: rgba(255,255,255,0.95); }
  .panel-more { margin-top: 10px; }
  .panel-more .panel-load-more { font-size: 12px; }
  .footer-note { margin-top: 18px; font-size: 13px; color: rgba(20, 33, 61, 0.68); }
  code { background: rgba(20,33,61,0.08); padding: 1px 6px; border-radius: 6px; }
"""


def _render_metric_card(label: str, value: int) -> str:
    return (
        '<article class="metric-card">'
        f'<p class="metric-label">{escape(label)}</p>'
        f'<p class="metric-value">{value}</p>'
        "</article>"
    )


def _render_list(
    title: str,
    rows: list[dict],
    key: str,
    secondary_key: str | None = None,
    *,
    panel_name: str | None = None,
    link_template: str | None = None,
    platform_filter: bool = False,
) -> str:
    """Render a context panel as an unordered list.

    ``panel_name`` enables client-side refresh: the <ul> gets ``data-panel`` so
    ``refreshPanel`` can swap its innerHTML after fetching the list endpoint.
    ``link_template`` is a Python ``str.format`` template (e.g.
    ``"/creators/{platform}/{creator_id}/view"``) turning each row into a clickable
    ``<a>`` to its detail page; rows without a template stay plain ``<li>``.
    ``platform_filter`` adds a ``<select>`` header to filter the panel by platform.
    """
    if not rows:
        body = '<li class="empty-row">暂无数据</li>'
    else:
        items = []
        for row in rows:
            primary = escape(str(row.get(key, "")))
            secondary = escape(str(row.get(secondary_key, ""))) if secondary_key else ""
            subtitle = f'<span class="row-secondary">{secondary}</span>' if secondary else ""
            if link_template:
                try:
                    href = link_template.format(**{k: str(v) for k, v in row.items()})
                except KeyError:
                    href = "#"
                primary_html = f'<a class="row-link" href="{href}">{primary}</a>'
            else:
                primary_html = f'<span class="row-primary">{primary}</span>'
            items.append(f'<li class="data-row">{primary_html}{subtitle}</li>')
        body = "".join(items)

    filter_html = ""
    if platform_filter:
        filter_html = (
            '<div class="panel-head">'
            '<select class="panel-filter" data-panel-filter>'
            '<option value="">全部平台</option>'
            '<option value="douyin">抖音</option>'
            '<option value="xiaohongshu">小红书</option>'
            '<option value="youtube">youtube</option>'
            "</select>"
            '<button class="ghost panel-refresh" data-panel-refresh type="button">刷新</button>'
            "</div>"
        )
    elif panel_name:
        # job_runs / reports have no platform filter — just a refresh button.
        filter_html = (
            '<div class="panel-head">'
            '<button class="ghost panel-refresh" data-panel-refresh type="button">刷新</button>'
            "</div>"
        )

    ul_attrs = f' data-panel="{escape(panel_name)}"' if panel_name else ""
    return (
        '<section class="panel">'
        f"<h2>{escape(title)}</h2>"
        f"{filter_html}"
        f"<ul{ul_attrs}>{body}</ul>"
        '<div class="panel-more"><button class="ghost panel-load-more" data-panel-load-more type="button">加载更多</button></div>'
        "</section>"
    )


def render_dashboard_page(payload: dict) -> str:
    """Delegate to the overview page (kept for import compatibility)."""
    return render_overview_page(payload)


# ---------------------------------------------------------------- legacy pieces
# The following CSS/JS/helpers remain in this file during the migration window
# so any still-imported symbols keep working. They are not used by the new
# App Shell homepage once Task 2 lands the dedicated overview page.

_PAGE_JS = r"""
(function () {
  const POLL_INTERVAL_MS = 1800;
  const ACTIVE_STATES = new Set(["submitting", "accepted", "running", "stale"]);
  const TERMINAL_STATES = new Set(["succeeded", "failed"]);

  const state = {
    status: "idle",
    taskId: null,
    taskType: null,
    lastEventId: 0,
    pollTimer: null,
    activeForm: "daily",
  };

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  const dailyForm = $("#daily-job-form");
  const collectForm = $("#manual-collect-form");
  const decisionForm = $("#content-decision-form");
  const importForm = $("#json-import-form");
  const multimodalForm = $("#multimodal-form");
  const modelSettingsForm = $("#model-settings-form");
  const tabs = $$(".tab");
  const statusCard = $("#status-card");
  const eventLog = $("#event-log");
  const resultBox = $("#result-box");

  const STATUS_LABELS = {
    idle: "空闲", submitting: "提交中", accepted: "已接受", running: "运行中",
    succeeded: "已完成", failed: "已失败", stale: "已过期",
  };
  const BUTTON_LABELS = {
    idle: null, submitting: "正在提交...", accepted: "任务运行中", running: "任务运行中",
    succeeded: "再次执行", failed: "重新执行", stale: "刷新状态",
  };

  function parseCsv(value) {
    return String(value || "").split(",").map((s) => s.trim()).filter(Boolean);
  }

  function setTab(target) {
    state.activeForm = target;
    tabs.forEach((t) => {
      const selected = t.dataset.target === target;
      t.setAttribute("aria-selected", selected ? "true" : "false");
    });
    dailyForm.hidden = target !== "daily";
    collectForm.hidden = target !== "collect";
    decisionForm.hidden = target !== "decision";
    importForm.hidden = target !== "import";
    multimodalForm.hidden = target !== "multimodal";
    modelSettingsForm.hidden = target !== "models";
  }
  tabs.forEach((t) => t.addEventListener("click", () => setTab(t.dataset.target)));

  function activeForm() {
    if (state.activeForm === "daily") return dailyForm;
    if (state.activeForm === "collect") return collectForm;
    if (state.activeForm === "decision") return decisionForm;
    if (state.activeForm === "import") return importForm;
    if (state.activeForm === "multimodal") return multimodalForm;
    return modelSettingsForm;
  }

  function setFieldError(form, message) {
    const el = form.querySelector("[data-field-error]");
    el.textContent = message || "";
  }

  function validateDaily(formData) {
    const platforms = parseCsv(formData.get("platforms"));
    const groups = parseCsv(formData.get("benchmark_group_ids"));
    if (!platforms.length) return "请至少填写一个平台。";
    if (!groups.length) return "请至少填写一个对标分组编号。";
    if (groups.some((g) => !/^\d+$/.test(g))) return "对标分组编号必须为数字。";
    return null;
  }
  function validateCollect(formData) {
    const platform = String(formData.get("platform") || "").trim();
    const ids = parseCsv(formData.get("creator_ids"));
    if (!["douyin", "xiaohongshu", "youtube"].includes(platform)) return "请选择支持的平台（douyin / xiaohongshu / youtube）。";
    if (platform === "douyin") return "抖音暂不支持实时采集，请使用 JSON 导入（POST /imports/json）或油猴导出脚本生成 JSON 后导入。";
    if (!ids.length) return "账号标识不能为空，请至少填写一个。";
    return null;
  }
  function validateDecision(formData) {
    const required = ["account_name", "vertical", "target_audience", "content_goal", "persona", "production_capacity"];
    for (const name of required) {
      const v = String(formData.get(name) || "").trim();
      if (!v) return `请填写 ${name}。`;
    }
    const platforms = parseCsv(formData.get("platforms"));
    if (!platforms.length) return "请至少填写一个平台（douyin / xiaohongshu / youtube）。";
    const bad = platforms.filter((p) => !["douyin", "xiaohongshu", "youtube"].includes(p));
    if (bad.length) return `不支持的平台：${bad.join(", ")}，请选择 douyin、xiaohongshu 或 youtube。`;
    const ids = parseCsv(formData.get("benchmark_creator_ids"));
    const groups = parseCsv(formData.get("benchmark_group_ids"));
    if (!ids.length && !groups.length) return "请至少填写一个对标账号ID或对标分组编号。";
    return null;
  }

  function setControlsLocked(locked) {
    const form = activeForm();
    $$("input, select", form).forEach((el) => { el.disabled = locked; });
    const btn = form.querySelector("[data-submit]");
    btn.disabled = locked;
  }

  function applyState() {
    const form = activeForm();
    const btn = form.querySelector("[data-submit]");
    const badge = form.querySelector("[data-status-badge]");
    const label = BUTTON_LABELS[state.status];
    if (label) btn.textContent = label;
    badge.textContent = STATUS_LABELS[state.status] || state.status;
    badge.className = "status-badge";
    if (state.status === "running" || state.status === "accepted" || state.status === "submitting") badge.classList.add("is-running");
    else if (state.status === "succeeded") badge.classList.add("is-succeeded");
    else if (state.status === "failed") badge.classList.add("is-failed");
    else if (state.status === "stale") badge.classList.add("is-stale");

    const locked = ACTIVE_STATES.has(state.status);
    setControlsLocked(locked);
    statusCard.className = "obs-card";
    if (state.status === "running") statusCard.classList.add("is-running");
    else if (state.status === "succeeded") statusCard.classList.add("is-succeeded");
    else if (state.status === "failed") statusCard.classList.add("is-failed");
  }

  function renderStatusCard(task) {
    if (!task) return;
    const setK = (k, v) => { const el = statusCard.querySelector(`[data-k="${k}"]`); if (el) el.textContent = v ?? "—"; };
    setK("task_type", task.task_type === "daily_job" ? "Daily Job" : task.task_type === "content_decision" ? "新账号决策" : task.task_type === "multimodal_analysis" ? "多模态分析" : "手动采集");
    setK("status", STATUS_LABELS[task.status] || task.status);
    setK("stage", task.stage || "—");
    setK("updated_at", task.updated_at ? formatTime(task.updated_at) : "—");
    setK("progress_message", task.progress_message || (task.status === "succeeded" ? "任务已完成" : "—"));
    setK("warnings", String((task.warnings || []).length));
  }

  function formatTime(iso) {
    try {
      const d = new Date(iso);
      return d.toLocaleTimeString("zh-CN", { hour12: false }) + " " + d.toLocaleDateString("zh-CN");
    } catch (_e) { return iso; }
  }

  function appendEvents(events) {
    if (!events.length) return;
    if (eventLog.querySelector(".empty")) eventLog.innerHTML = "";
    const atBottom = eventLog.scrollTop + eventLog.clientHeight >= eventLog.scrollHeight - 24;
    for (const ev of events) {
      const row = document.createElement("div");
      row.className = "event-row";
      row.innerHTML =
        `<span>${ev.timestamp ? formatTime(ev.timestamp) : ""}</span>` +
        `<span>${ev.stage || ""}</span>` +
        `<span class="lvl lvl-${ev.level}">${ev.level}</span>` +
        `<span>${ev.message || ""}</span>`;
      eventLog.appendChild(row);
      state.lastEventId = Math.max(state.lastEventId, ev.event_id || 0);
    }
    if (atBottom) eventLog.scrollTop = eventLog.scrollHeight;
  }

  function renderResult(task) {
    if (state.status === "succeeded") {
      const art = task.artifacts || {};
      const rs = task.result_summary || {};
      const warnings = task.warnings || [];
      const warnHtml = warnings.length
        ? `<div class="hint" style="color:var(--warn);margin-top:8px">警告（${warnings.length}）：${escapeHtml(warnings.join("； "))}</div>`
        : "";
      let statsHtml;
      if (task.task_type === "content_decision") {
        const enhancedBadge = rs.enhanced ? '<span style="color:var(--accent);margin-left:6px">[LLM打磨]</span>' : "";
        statsHtml = `<div class="hint" style="margin-top:8px">证据 ${rs.evidence_count ?? 0} 条 · 选题 ${rs.opportunities_count ?? 0} 个 · 日历 ${rs.calendar_items_count ?? 0} 天${enhancedBadge}</div>` +
          (rs.positioning_summary ? `<div class="hint" style="margin-top:4px">定位：${escapeHtml(rs.positioning_summary)}</div>` : "");
      } else if (task.task_type === "multimodal_analysis") {
        statsHtml = `<div class="hint" style="margin-top:8px">多模态分析：成功 ${rs.created ?? 0} · 失败 ${rs.failed ?? 0} · 跳过 ${rs.skipped ?? 0} · 共 ${rs.total ?? 0}</div>`;
      } else {
        const persisted = rs.persisted || {};
        statsHtml = `<div class="hint" style="margin-top:8px">入库：创作者 ${persisted.creators ?? 0} · 内容 ${persisted.content_items ?? 0} · 信号 ${persisted.signal_events ?? 0} · 任务 ${persisted.job_runs ?? 0}</div>`;
      }
      const reportPath = art.report_path || rs.report_artifact;
      const reportLine = reportPath
        ? `<p class="artifact-path">报告：${escapeHtml(reportPath)}</p>` + downloadBtn(reportPath)
        : '<p class="artifact-path">多模态分析无报告产物，结果见内容详情页。</p>';
      resultBox.innerHTML = reportLine + statsHtml + warnHtml;
    } else if (state.status === "failed") {
      const raw = escapeHtml(JSON.stringify(task.error_payload || task, null, 2));
      resultBox.innerHTML =
        `<p style="color:var(--err);font-weight:600;margin:0 0 6px">${escapeHtml(task.error_message || "任务执行失败。")}</p>` +
        `<p class="hint">建议：检查输入参数与 .env 配置后，点击「重新执行」重试。</p>` +
        `<details class="diag"><summary>查看诊断详情</summary><pre>${raw}</pre></details>`;
    }
  }

  // G1 UI: a download button when a report artifact exists. report_name is the
  // basename of the path (the download route keys off the filename in report_dir).
  function downloadBtn(reportPath) {
    if (!reportPath) return "";
    const parts = String(reportPath).split("/").filter(Boolean);
    const name = parts[parts.length - 1];
    if (!name) return "";
    return `<div style="margin-top:6px"><a class="btn" href="/reports/${encodeURIComponent(name)}/download">下载报告</a></div>`;
  }

  function escapeHtml(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  async function pollOnce() {
    if (!state.taskId) return;
    try {
      const [taskRes, evRes] = await Promise.all([
        fetch(`/workbench/tasks/${state.taskId}`),
        fetch(`/workbench/tasks/${state.taskId}/events?after_event_id=${state.lastEventId}`),
      ]);
      if (!taskRes.ok) return;
      const task = await taskRes.json();
      const evData = evRes.ok ? await evRes.json() : { events: [] };
      appendEvents(evData.events || []);
      const prev = state.status;
      state.status = task.status;
      renderStatusCard(task);
      applyState();
      if (TERMINAL_STATES.has(state.status)) {
        renderResult(task);
        stopPolling();
      } else if (prev !== state.status) {
        renderResult(task);
      }
    } catch (_e) {
      /* transient network error; keep polling */
    }
  }

  function startPolling() {
    stopPolling();
    pollOnce();
    state.pollTimer = setInterval(pollOnce, POLL_INTERVAL_MS);
  }
  function stopPolling() {
    if (state.pollTimer) { clearInterval(state.pollTimer); state.pollTimer = null; }
  }

  document.addEventListener("visibilitychange", () => {
    if (document.hidden) stopPolling();
    else if (ACTIVE_STATES.has(state.status)) startPolling();
  });

  async function submitTask(url, body) {
    state.status = "submitting";
    applyState();
    try {
      const res = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const data = await res.json();
      if (!res.ok) {
        state.status = "failed";
        renderResult({ error_message: data.detail || `请求失败：${res.status}`, error_payload: data });
        applyState();
        return;
      }
      state.taskId = data.task_id;
      state.taskType = data.task_type;
      state.status = data.status || "accepted";
      state.lastEventId = 0;
      appendEvents(data.events || []);
      renderStatusCard(data);
      applyState();
      if (TERMINAL_STATES.has(state.status)) { renderResult(data); }
      else startPolling();
    } catch (e) {
      state.status = "failed";
      renderResult({ error_message: "网络错误，提交未完成。", error_payload: { detail: String(e) } });
      applyState();
    }
  }

  dailyForm.addEventListener("submit", (e) => {
    e.preventDefault();
    if (ACTIVE_STATES.has(state.status)) return;
    const fd = new FormData(dailyForm);
    const err = validateDaily(fd);
    setFieldError(dailyForm, err);
    if (err) return;
    submitTask("/workbench/tasks/daily-job", {
      platforms: parseCsv(fd.get("platforms")),
      benchmark_group_ids: parseCsv(fd.get("benchmark_group_ids")).map(Number),
      report_dir: String(fd.get("report_dir") || "").trim() || null,
    });
  });

  collectForm.addEventListener("submit", (e) => {
    e.preventDefault();
    if (ACTIVE_STATES.has(state.status)) return;
    const fd = new FormData(collectForm);
    const err = validateCollect(fd);
    setFieldError(collectForm, err);
    if (err) return;
    submitTask("/workbench/tasks/manual-collect", {
      platform: String(fd.get("platform") || "").trim(),
      creator_ids: parseCsv(fd.get("creator_ids")),
      report_dir: String(fd.get("report_dir") || "").trim() || null,
    });
  });

  decisionForm.addEventListener("submit", (e) => {
    e.preventDefault();
    if (ACTIVE_STATES.has(state.status)) return;
    const fd = new FormData(decisionForm);
    const err = validateDecision(fd);
    setFieldError(decisionForm, err);
    if (err) return;
    submitTask("/workbench/tasks/content-decision", {
      account_name: String(fd.get("account_name") || "").trim(),
      vertical: String(fd.get("vertical") || "").trim(),
      target_audience: String(fd.get("target_audience") || "").trim(),
      platforms: parseCsv(fd.get("platforms")),
      benchmark_creator_ids: parseCsv(fd.get("benchmark_creator_ids")),
      benchmark_group_ids: parseCsv(fd.get("benchmark_group_ids")).map(Number).filter((v) => !Number.isNaN(v)),
      content_goal: String(fd.get("content_goal") || "").trim(),
      persona: String(fd.get("persona") || "").trim(),
      production_capacity: String(fd.get("production_capacity") || "").trim(),
      excluded_topics: parseCsv(fd.get("excluded_topics")),
      exclude_commerce: true,
      enhance: fd.get("enhance") === "on",
      report_dir: String(fd.get("report_dir") || "").trim() || null,
    });
  });

  // Multimodal analysis task (Task 3/5 UI): runs the configured multimodal model
  // against a creator's imported content. Shares the same single-active-task guard
  // + polling as the other workbench tasks.
  multimodalForm.addEventListener("submit", (e) => {
    e.preventDefault();
    if (ACTIVE_STATES.has(state.status)) return;
    const fd = new FormData(multimodalForm);
    const platform = String(fd.get("mm_platform") || "").trim();
    const creatorId = String(fd.get("mm_creator_id") || "").trim();
    const limit = Number(fd.get("mm_limit") || 20) || 20;
    if (!["douyin", "xiaohongshu", "youtube"].includes(platform)) {
      setFieldError(multimodalForm, "请选择支持的平台。");
      return;
    }
    if (!creatorId) {
      setFieldError(multimodalForm, "创作者 ID 不能为空。");
      return;
    }
    setFieldError(multimodalForm, "");
    submitTask("/workbench/tasks/multimodal-analysis", {
      platform,
      creator_id: creatorId,
      limit,
      strategy: "standard",
      modalities: ["image", "video", "audio"],
      skip_existing: true,
      generate_assets: fd.get("mm_generate_assets") === "on",
    });
  });

  // Model settings (Task 5 UI): load existing config on page show, then wire the
  // two save buttons. API keys are password inputs and never pre-filled — only the
  // has_api_key status line tells the user a key is already configured.
  async function loadModelSettings() {
    try {
      const res = await fetch("/settings/models");
      if (!res.ok) return;
      const data = await res.json();
      const t = data.text || {};
      document.querySelector("#text-base-url").value = t.base_url || "";
      document.querySelector("#text-model-name").value = t.model_name || "";
      document.querySelector("#text-enabled").checked = Boolean(t.enabled);
      document.querySelector("#text-model-status").textContent = t.has_api_key ? "API Key：已配置" : "API Key：未配置";

      const m = data.multimodal || {};
      document.querySelector("#multi-provider").value = m.provider || "mimo";
      document.querySelector("#multi-base-url").value = m.base_url || "";
      document.querySelector("#multi-model-name").value = m.model_name || "mimo-v2.5";
      document.querySelector("#multi-enabled").checked = Boolean(m.enabled);
      const strat = m.strategy || {};
      document.querySelector("#multi-max-video-seconds").value = strat.max_video_seconds ?? 90;
      document.querySelector("#multi-max-frames").value = strat.max_frames ?? 12;
      document.querySelector("#multi-analyze-audio").checked = strat.analyze_audio !== false;
      document.querySelector("#multi-generate-assets").checked = strat.generate_assets !== false;
      document.querySelector("#multi-model-status").textContent = m.has_api_key ? "API Key：已配置" : "API Key：未配置";
    } catch (_e) { /* settings unavailable; form stays editable */ }
  }

  const textModelForm = document.querySelector("#text-model-form");
  if (textModelForm) {
    textModelForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const btn = e.submitter || textModelForm.querySelector("button[type=submit]");
      btn.disabled = true;
      try {
        const res = await fetch("/settings/models/text", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            provider: "openai_compatible",
            base_url: document.querySelector("#text-base-url").value,
            model_name: document.querySelector("#text-model-name").value,
            api_key: document.querySelector("#text-api-key").value,
            enabled: document.querySelector("#text-enabled").checked,
          }),
        });
        const errEl = document.querySelector("#text-model-error");
        if (!res.ok) {
          const data = await res.json().catch(() => ({}));
          errEl.textContent = data.detail || ("保存失败：" + res.status);
        } else {
          errEl.textContent = "";
          document.querySelector("#text-model-status").textContent = "保存成功";
        }
        await loadModelSettings();
      } finally {
        btn.disabled = false;
      }
    });
  }

  const multiModelForm = document.querySelector("#multimodal-model-form");
  if (multiModelForm) {
    multiModelForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const btn = e.submitter || multiModelForm.querySelector("button[type=submit]");
      btn.disabled = true;
      try {
        const res = await fetch("/settings/models/multimodal", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            provider: document.querySelector("#multi-provider").value,
            base_url: document.querySelector("#multi-base-url").value,
            model_name: document.querySelector("#multi-model-name").value,
            api_key: document.querySelector("#multi-api-key").value,
            enabled: document.querySelector("#multi-enabled").checked,
            capabilities: ["text", "image", "video", "audio"],
            strategy: {
              max_video_seconds: Number(document.querySelector("#multi-max-video-seconds").value),
              max_frames: Number(document.querySelector("#multi-max-frames").value),
              frame_strategy: "opening_dense",
              analyze_audio: document.querySelector("#multi-analyze-audio").checked,
              save_intermediate_frames: false,
              generate_assets: document.querySelector("#multi-generate-assets").checked,
            },
          }),
        });
        const errEl = document.querySelector("#multi-model-error");
        if (!res.ok) {
          const data = await res.json().catch(() => ({}));
          errEl.textContent = data.detail || ("保存失败：" + res.status);
        } else {
          errEl.textContent = "";
          document.querySelector("#multi-model-status").textContent = "保存成功";
        }
        await loadModelSettings();
      } finally {
        btn.disabled = false;
      }
    });
  }

  loadModelSettings();

  // JSON upload import (P2.2 — G3 UI). Synchronous route (not the workbench runner),
  // so it bypasses the single-active-task guard. On success, refresh the context
  // panels so the new data appears without a full-page reload.
  importForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(importForm);
    const file = fd.get("import_file");
    const errEl = importForm.querySelector("[data-field-error]");
    const badge = importForm.querySelector("[data-status-badge]");
    if (!file || !file.name) { errEl.textContent = "请选择一个 .json 文件。"; return; }
    if (!file.name.toLowerCase().endsWith(".json")) { errEl.textContent = "请上传 .json 文件。"; return; }
    errEl.textContent = "";
    badge.textContent = "上传中";
    badge.className = "status-badge is-running";
    const body = new FormData();
    body.append("file", file);
    if (fd.get("report_dir")) body.append("report_dir", String(fd.get("report_dir")).trim());
    try {
      const res = await fetch("/imports/json/upload", { method: "POST", body });
      const data = await res.json();
      if (!res.ok) {
        badge.textContent = "失败";
        badge.className = "status-badge is-failed";
        errEl.textContent = data.detail || ("上传失败：" + res.status);
        return;
      }
      badge.textContent = "已导入";
      badge.className = "status-badge is-succeeded";
      const persisted = (data.persisted) || {};
      resultBox.innerHTML =
        '<p class="artifact-path">报告：' + escapeHtml(data.report_artifact || "—") + '</p>' +
        '<div class="hint" style="margin-top:8px">入库：创作者 ' + (persisted.creators ?? 0) +
        ' · 内容 ' + (persisted.content_items ?? 0) + ' · 信号 ' + (persisted.signal_events ?? 0) + '</div>';
      // Refresh all context panels so the new rows appear.
      document.dispatchEvent(new CustomEvent("intel:refresh-panels"));
    } catch (eErr) {
      badge.textContent = "失败";
      badge.className = "status-badge is-failed";
      errEl.textContent = "网络错误：" + String(eErr);
    }
  });

  // Rehydrate the latest task on load (refresh-safe, spec §24).
  fetch("/workbench/tasks/latest")
    .then((r) => r.json())
    .then((payload) => {
      const task = payload.task;
      if (!task) return;
      state.taskId = task.task_id;
      state.taskType = task.task_type;
      state.status = task.status;
      state.lastEventId = 0;
      const tabByType = { daily_job: "daily", manual_collect: "collect", content_decision: "decision", multimodal_analysis: "multimodal" };
      setTab(tabByType[task.task_type] || "daily");
      renderStatusCard(task);
      appendEvents(task.events || []);
      applyState();
      if (TERMINAL_STATES.has(state.status)) renderResult(task);
      else if (ACTIVE_STATES.has(state.status)) startPolling();
    })
    .catch(() => { /* ignore on fresh installs */ });
})();
"""


_PANEL_JS = r"""
// Context-panel dynamic refresh (G7): swap a panel's <ul> innerHTML by fetching
// the list endpoint, no full-page reload. Each panel tracks its own offset so
// "load more" appends rather than replaces. Independent of the task poller.
(function () {
  const PANELS = {
    job_runs:     { endpoint: "/job-runs",          key: "job_runs",     rowHtml: rowJob },
    signal_events:{ endpoint: "/signal-events",    key: "signal_events",rowHtml: rowSignal, platform: true },
    creators:     { endpoint: "/creators",          key: "creators",     rowHtml: rowCreator, platform: true, link: "/creators/{platform}/{creator_id}/view" },
    content_items:{ endpoint: "/content-items",    key: "content_items",rowHtml: rowContent, platform: true, link: "/content-items/{platform}/{content_id}/view" },
    reports:      { endpoint: "/reports/recent",   key: "reports",      rowHtml: rowReport, link: "/reports/{name}/download" },
  };
  const state = {};  // panel -> { platform, offset, limit }
  const LIMIT = 10;

  function esc(s){ return String(s==null?"":s).replace(/[&<>"']/g, function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c];}); }
  function rowJob(r){ return '<li class="data-row"><span class="row-primary">'+esc(r.job_name)+'</span><span class="row-secondary">'+esc(r.status)+'</span></li>'; }
  function rowSignal(r){ return '<li class="data-row"><span class="row-primary">'+esc(r.signal_type)+'</span><span class="row-secondary">'+esc(r.entity_id)+'</span></li>'; }
  function rowCreator(r){ return '<li class="data-row">'+linked("/creators/"+enc(r.platform)+"/"+enc(r.creator_id)+"/view", esc(r.nickname))+'<span class="row-secondary">'+esc(r.creator_id)+'</span></li>'; }
  function rowContent(r){ return '<li class="data-row">'+linked("/content-items/"+enc(r.platform)+"/"+enc(r.content_id)+"/view", esc(r.title||"(无标题)"))+'<span class="row-secondary">'+esc(r.content_id)+'</span></li>'; }
  function rowReport(r){ return '<li class="data-row"><a class="row-link" href="/reports/'+enc(r.name)+'/download">'+esc(r.name)+'</a><span class="row-secondary">下载</span></li>'; }
  function enc(s){ return encodeURIComponent(String(s==null?"":s)); }
  function linked(href, label){ return '<a class="row-link" href="'+href+'">'+label+'</a>'; }

  async function fetchPanel(name, { append = false } = {}) {
    const cfg = PANELS[name];
    if (!cfg) return;
    const st = state[name] || (state[name] = { platform: "", offset: 0 });
    const params = new URLSearchParams();
    if (cfg.platform && st.platform) params.set("platform", st.platform);
    params.set("limit", String(LIMIT));
    params.set("offset", String(append ? st.offset : 0));
    const url = cfg.endpoint + (params.toString() ? "?" + params.toString() : "");
    try {
      const r = await fetch(url);
      if (!r.ok) return;
      const data = await r.json();
      const rows = data[cfg.key] || [];
      const ul = document.querySelector('ul[data-panel="' + name + '"]');
      if (!ul) return;
      const html = rows.length ? rows.map(cfg.rowHtml).join("") : '<li class="empty-row">暂无数据</li>';
      if (append) {
        // remove any empty-row placeholder before appending
        const empty = ul.querySelector(".empty-row");
        if (empty) empty.remove();
        ul.insertAdjacentHTML("beforeend", html);
        st.offset += rows.length;
      } else {
        ul.innerHTML = html;
        st.offset = rows.length;
      }
    } catch (_e) { /* transient network error; keep existing rows */ }
  }

  function panelOf(el) {
    const panel = el.closest(".panel");
    return panel ? panel.querySelector("ul[data-panel]")?.dataset.panel : null;
  }

  document.addEventListener("click", function (e) {
    const refresh = e.target.closest("[data-panel-refresh]");
    if (refresh) {
      const name = panelOf(refresh);
      if (name) fetchPanel(name);
      return;
    }
    const more = e.target.closest("[data-panel-load-more]");
    if (more) {
      const name = panelOf(more);
      if (name) fetchPanel(name, { append: true });
      return;
    }
  });

  // Allow other scripts (e.g. the import-form handler) to trigger a panel refresh.
  document.addEventListener("intel:refresh-panels", function () {
    Object.keys(PANELS).forEach(function (name) { fetchPanel(name); });
  });

  document.addEventListener("change", function (e) {
    const sel = e.target.closest("[data-panel-filter]");
    if (!sel) return;
    const name = panelOf(sel);
    if (!name) return;
    if (state[name]) state[name].platform = sel.value;
    fetchPanel(name);
  });

  // Initial fetch on load so panels reflect current data even before any task runs.
  Object.keys(PANELS).forEach(function (name) { fetchPanel(name); });
})();
"""
