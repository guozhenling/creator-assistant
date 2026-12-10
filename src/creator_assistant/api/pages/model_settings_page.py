"""Model settings page: ``/settings/models/view``.

Loads the current safe config from ``GET /settings/models`` on page load and
wires the two save buttons to ``POST /settings/models/text`` and
``POST /settings/models/multimodal``. API keys are password inputs and never
pre-filled — the page only shows ``has_api_key`` status ("已配置" / "未配置").
No key value ever reaches the rendered HTML.
"""

from creator_assistant.api.ui.layout import render_app_shell


def _text_model_form() -> str:
    return (
        '<section class="panel"><h2>文本模型</h2>'
        '<p class="muted">OpenAI-compatible 文本模型，用于标题范式归纳与决策定位打磨。</p>'
        '<form id="text-model-form" class="inline">'
        '<label>Provider <input name="provider" value="openai_compatible" /></label>'
        '<label>Base URL <input name="base_url" id="text-base-url" placeholder="OpenAI-compatible endpoint" /></label>'
        '<label>模型名称 <input name="model_name" id="text-model-name" /></label>'
        '<label>API Key <input type="password" name="api_key" id="text-api-key" placeholder="留空则保留已有 Key" /></label>'
        '<label class="checkbox-row"><input type="checkbox" name="enabled" id="text-enabled" checked /> <span>启用文本模型</span></label>'
        '<div class="field-error" data-field-error id="text-model-error"></div>'
        '<div class="submit-row"><button type="submit" class="primary btn" data-submit>保存文本模型</button>'
        '<span class="status-badge" id="text-model-status">—</span></div>'
        "</form></section>"
    )


def _multimodal_model_form() -> str:
    return (
        '<section class="panel"><h2>多模态模型</h2>'
        '<p class="muted">用于封面、视频结构、音频风格与视频生成资产包。默认 mimo-v2.5。</p>'
        '<label>Provider <input name="provider" id="multi-provider" value="mimo" /></label>'
        '<label>Base URL <input name="base_url" id="multi-base-url" /></label>'
        '<label>模型名称 <input name="model_name" id="multi-model-name" value="mimo-v2.5" /></label>'
        '<label>API Key <input type="password" name="api_key" id="multi-api-key" placeholder="留空则保留已有 Key" /></label>'
        '<label>最大视频秒数 <input type="number" name="max_video_seconds" id="multi-max-video-seconds" value="90" min="1" max="600" /></label>'
        '<label>最大抽帧数 <input type="number" name="max_frames" id="multi-max-frames" value="12" min="1" max="60" /></label>'
        '<label class="checkbox-row"><input type="checkbox" name="analyze_audio" id="multi-analyze-audio" checked /> <span>分析音频/BGM</span></label>'
        '<label class="checkbox-row"><input type="checkbox" name="generate_assets" id="multi-generate-assets" checked /> <span>输出视频生成资产包</span></label>'
        '<label class="checkbox-row"><input type="checkbox" name="enabled" id="multi-enabled" checked /> <span>启用多模态模型</span></label>'
        '<div class="field-error" data-field-error id="multi-model-error"></div>'
        '<div class="submit-row"><button type="submit" class="primary btn" id="multi-save">保存多模态模型</button>'
        '<span class="status-badge" id="multi-model-status">—</span></div>'
        "</section>"
    )


_SETTINGS_JS = r"""
(function () {
  function esc(s){ return String(s==null?"":s).replace(/[&<>"']/g, function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c];}); }
  const q = function(sel){ return document.querySelector(sel); };


  async function loadModelSettings() {
    try {
      const res = await fetch("/settings/models");
      if (!res.ok) return;
      const data = await res.json();
      const t = data.text || {};
      q("#text-base-url").value = t.base_url || "";
      q("#text-model-name").value = t.model_name || "";
      q("#text-enabled").checked = Boolean(t.enabled);
      q("#text-model-status").textContent = t.has_api_key ? "API Key：已配置" : "API Key：未配置";

      const m = data.multimodal || {};
      q("#multi-provider").value = m.provider || "mimo";
      q("#multi-base-url").value = m.base_url || "";
      q("#multi-model-name").value = m.model_name || "mimo-v2.5";
      q("#multi-enabled").checked = Boolean(m.enabled);
      const strat = m.strategy || {};
      q("#multi-max-video-seconds").value = strat.max_video_seconds ?? 90;
      q("#multi-max-frames").value = strat.max_frames ?? 12;
      const audioEl = q("#multi-analyze-audio"); if (audioEl) audioEl.checked = strat.analyze_audio !== false;
      const genEl = q("#multi-generate-assets"); if (genEl) genEl.checked = strat.generate_assets !== false;
      q("#multi-model-status").textContent = m.has_api_key ? "API Key：已配置" : "API Key：未配置";

    } catch (_e) { /* settings unavailable; form stays editable */ }
  }

  const textForm = q("#text-model-form");
  if (textForm) {
    textForm.addEventListener("submit", async function (e) {
      e.preventDefault();
      const btn = e.submitter || textForm.querySelector("button[type=submit]");
      btn.disabled = true;
      try {
        const res = await fetch("/settings/models/text", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            provider: q("#text-base-url").value ? "openai_compatible" : "openai_compatible",
            base_url: q("#text-base-url").value,
            model_name: q("#text-model-name").value,
            api_key: q("#text-api-key").value,
            enabled: q("#text-enabled").checked,
          }),
        });
        const errEl = q("#text-model-error");
        if (!res.ok) {
          const data = await res.json().catch(function () { return {}; });
          errEl.textContent = data.detail || ("保存失败：" + res.status);
        } else {
          errEl.textContent = "";
          q("#text-model-status").textContent = "保存成功";
        }
        await loadModelSettings();
      } finally {
        btn.disabled = false;
      }
    });
  }

  const multiSave = q("#multi-save");
  if (multiSave) {
    multiSave.addEventListener("click", async function (e) {
      e.preventDefault();
      multiSave.disabled = true;
      try {
        const res = await fetch("/settings/models/multimodal", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            provider: q("#multi-provider").value,
            base_url: q("#multi-base-url").value,
            model_name: q("#multi-model-name").value,
            api_key: q("#multi-api-key").value,
            enabled: q("#multi-enabled").checked,
            capabilities: ["text", "image", "video", "audio"],
            strategy: {
              max_video_seconds: Number(q("#multi-max-video-seconds").value),
              max_frames: Number(q("#multi-max-frames").value),
              frame_strategy: "opening_dense",
              analyze_audio: q("#multi-analyze-audio").checked,
              save_intermediate_frames: false,
              generate_assets: q("#multi-generate-assets").checked,
            },
          }),
        });
        const errEl = q("#multi-model-error");
        if (!res.ok) {
          const data = await res.json().catch(function () { return {}; });
          errEl.textContent = data.detail || ("保存失败：" + res.status);
        } else {
          errEl.textContent = "";
          q("#multi-model-status").textContent = "保存成功";
        }
        await loadModelSettings();
      } finally {
        multiSave.disabled = false;
      }
    });
  }


  loadModelSettings();
})();
"""


def render_model_settings_page(payload: dict) -> str:
    body = '<section class="grid-2">' + _text_model_form() + _multimodal_model_form() + "</section>"
    return render_app_shell(
        active="model_settings",
        title="模型设置",
        subtitle="配置文本模型、多模态模型、分析策略和使用范围。",
        body_html=body,
        payload=payload,
        extra_js=_SETTINGS_JS,
    )
