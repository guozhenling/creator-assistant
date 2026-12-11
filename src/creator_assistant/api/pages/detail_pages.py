"""Server-rendered detail pages for the workbench (P1).

Each function returns a full HTML document via ``render_detail_page``. The pages
fetch JSON from the P0 read endpoints at runtime (creator detail, content-item
detail, content-decision detail) and render charts with the shared ``makeChart``
helper — which degrades to a note when the Chart.js CDN is unreachable.

Pages:
- ``render_creator_detail_page`` — creator header + hook-paradigm donut +
  top-content bar chart + content table (load-more).
- ``render_content_item_detail_page`` — content header + metric trend line chart +
  cover-feature card.
- ``render_content_decision_list_page`` — recent decision runs, each linking to detail.
- ``render_content_decision_detail_page`` — run header + opportunity bar chart +
  opportunities table + 30-day calendar grid + execution-brief accordions +
  report download button.
- ``render_paradigm_view_page`` — creator + paradigm-type selectors + analyze button.

No build system: HTML/CSS/JS inline. Path convention: JSON detail at
``/creators/{p}/{id}``, HTML detail at ``/creators/{p}/{id}/view``.
"""

from __future__ import annotations

from json import dumps

from creator_assistant.api._page_common import render_detail_page


def _json_blob(obj) -> str:
    """Serialize server data as a JSON blob injected into the page so the inline
    script stays a plain string (no f-string brace escaping)."""
    return dumps(obj, ensure_ascii=False, default=str)


# ----------------------------------------------------------------- creator detail


def render_creator_detail_page(platform: str, creator_id: str) -> str:
    body = """
      <div class="hero">
        <p class="eyebrow">创作者详情</p>
        <h1 id="creator-name">加载中…</h1>
        <div class="meta-row" id="creator-meta"></div>
      </div>

      <div class="grid cols-2">
        <section class="panel">
          <h2>标题钩子范式分布</h2>
          <div class="chart-wrap" style="min-height:240px"><canvas id="hook-chart" height="240"></canvas></div>
          <p class="muted" id="hook-summary"></p>
        </section>
        <section class="panel">
          <h2>高赞内容 Top 20</h2>
          <div class="chart-wrap" style="min-height:240px"><canvas id="top-chart" height="240"></canvas></div>
        </section>
      </div>

      <section class="panel" style="margin-top:16px">
        <h2>内容条目</h2>
        <table class="data">
          <thead><tr><th>标题</th><th>点赞</th><th>评论</th><th>播放</th></tr></thead>
          <tbody id="content-tbody"><tr><td colspan="4" class="empty">加载中…</td></tr></tbody>
        </table>
        <div style="margin-top:12px"><button class="btn ghost" id="load-more" data-offset="0">加载更多</button></div>
      </section>

      <section class="panel" style="margin-top:16px">
        <h2>范式快链</h2>
        <a class="btn ghost" id="link-hook" href="#">查看 hook 范式</a>
        <a class="btn ghost" id="link-cover" href="#">查看 cover 范式</a>
        <a class="btn ghost" id="link-title" href="#">查看 title 范式</a>
      </section>
    """
    bootstrap = {"platform": platform, "creator_id": creator_id}
    js = r"""
    (function(){
      const meta = window.__PAGE__;
      const detailUrl = `/creators/${meta.platform}/${meta.creator_id}`;
      function fmt(n){ if(n==null) return "—"; if(n>=10000) return (n/10000).toFixed(1)+"万"; return String(n); }

      fetchJSON(detailUrl).then(function(d){
        const c = d.creator || {};
        document.getElementById("creator-name").textContent = c.nickname || c.creator_id || "(未知)";
        const meta = [c.platform, c.creator_id, c.profile_url, c.bio].filter(Boolean);
        document.getElementById("creator-meta").innerHTML = meta.map(escapeHtml).join(" · ");

        // hook donut from the latest hook paradigm, if present
        const hookP = (d.paradigms||[]).find(function(p){return p.paradigm_type==="hook";});
        if(hookP){
          const dist = hookP.paradigm_data.distribution || {};
          const labels = Object.keys(dist);
          const data = labels.map(function(k){return dist[k].count || 0;});
          makeChart("hook-chart","doughnut",labels,[{label:"钩子类型",data:data,backgroundColor:["#0e6e66","#2347b8","#17703a","#9a4a0b","#6a6a72"]}],{plugins:{legend:{position:"right"}}});
          document.getElementById("hook-summary").textContent = "主导钩子：" + (hookP.paradigm_data.dominant_type||"—") + "（共 " + (hookP.paradigm_data.total||0) + " 条）";
        } else {
          document.getElementById("hook-summary").textContent = "尚未运行 hook 范式，可在范式页运行。";
        }

        // top-content bar chart
        const items = (d.content_items||[]).slice(0,20);
        const bars = items.map(function(it){ return (it.latest_metrics||{}).like_count || 0; });
        const titles = items.map(function(it){ return (it.title||"").slice(0,16); });
        makeChart("top-chart","bar",titles,[{label:"点赞",data:bars,backgroundColor:"#0e6e66"}],{indexAxis:"y",plugins:{legend:{display:false}}});

        // content table
        const tbody = document.getElementById("content-tbody");
        tbody.innerHTML = items.length ? items.map(function(it){
          const m = it.latest_metrics || {};
          return "<tr><td><a class=\"row-link\" href=\"/content-items/"+encodeURIComponent(it.platform)+"/"+encodeURIComponent(it.content_id)+"/view\">"+escapeHtml(it.title||"(无标题)")+"</a></td>"
            + "<td>"+fmt(m.like_count)+"</td><td>"+fmt(m.comment_count)+"</td><td>"+fmt(m.view_count)+"</td></tr>";
        }).join("") : '<tr><td colspan="4" class="empty">暂无内容</td></tr>';

        // paradigm quick links
        const pv = "/paradigms/view?creator_id="+encodeURIComponent(c.creator_id)+"&platform="+encodeURIComponent(c.platform);
        document.getElementById("link-hook").href = pv+"&paradigm_type=hook";
        document.getElementById("link-cover").href = pv+"&paradigm_type=cover";
        document.getElementById("link-title").href = pv+"&paradigm_type=title";
      }).catch(function(e){
        document.getElementById("content-tbody").innerHTML = '<tr><td colspan="4" class="error-box">加载失败：'+escapeHtml(e.message)+'</td></tr>';
      });

      document.getElementById("load-more").addEventListener("click", function(){
        const btn = this; const off = parseInt(btn.dataset.offset||"0",10)+20;
        fetchJSON(`/content-items?platform=${meta.platform}&creator_id=${meta.creator_id}&limit=20&offset=${off}`).then(function(d){
          const tbody = document.getElementById("content-tbody");
          (d.content_items||[]).forEach(function(it){
            const m = it.latest_metrics || {};
            const tr = document.createElement("tr");
            tr.innerHTML = '<td><a class="row-link" href="/content-items/'+encodeURIComponent(it.platform)+'/'+encodeURIComponent(it.content_id)+'/view">'+escapeHtml(it.title||"(无标题)")+'</a></td>'
              + '<td>'+fmt(m.like_count)+'</td><td>'+fmt(m.comment_count)+'</td><td>'+fmt(m.view_count)+'</td>';
            tbody.appendChild(tr);
          });
          btn.dataset.offset = String(off);
        });
      });
    })();
    """
    return render_detail_page(
        title="创作者详情",
        active="home",
        body_html=body,
        extra_js=f"window.__PAGE__ = {_json_blob(bootstrap)};\n{js}",
    )


# ----------------------------------------------------------------- content-item detail


def render_content_item_detail_page(platform: str, content_id: str) -> str:
    body = """
      <div class="hero">
        <p class="eyebrow">内容条目详情</p>
        <h1 id="item-title">加载中…</h1>
        <div class="meta-row" id="item-meta"></div>
      </div>

      <section class="panel" style="margin-top:18px">
        <h2>互动指标趋势</h2>
        <div class="chart-wrap" style="min-height:280px"><canvas id="trend-chart" height="280"></canvas></div>
        <p class="muted">每次导入写入一条快照，趋势线展示点赞/评论/播放随时间变化。</p>
      </section>

      <div class="grid cols-2" style="margin-top:16px">
        <section class="panel">
          <h2>封面特征</h2>
          <div id="cover-card"><p class="empty">加载中…</p></div>
        </section>
        <section class="panel">
          <h2>video_details</h2>
          <details class="acc"><summary>展开 JSON</summary><pre id="vd-json" style="margin:8px 0 0;font-size:11.5px;white-space:pre-wrap;word-break:break-word"></pre></details>
        </section>
      </div>
    """
    bootstrap = {"platform": platform, "content_id": content_id}
    js = r"""
    (function(){
      const meta = window.__PAGE__;
      function fmt(n){ if(n==null) return "—"; if(n>=10000) return (n/10000).toFixed(1)+"万"; return String(n); }
      fetchJSON(`/content-items/${meta.platform}/${meta.content_id}`).then(function(d){
        const it = d.content_item || {};
        document.getElementById("item-title").textContent = it.title || it.content_id || "(无标题)";
        document.getElementById("item-meta").innerHTML = [
          it.platform, '<a href="/creators/'+encodeURIComponent(it.platform)+'/'+encodeURIComponent(it.creator_id)+'/view">创作者 '+escapeHtml(it.creator_id)+'</a>'
        ].join(" · ");

        // trend chart
        const snaps = d.metric_snapshots || [];
        const labels = snaps.map(function(s){return (s.snapshot_time||"").slice(5,16);});
        function ds(label,key,color){ return {label:label,data:snaps.map(function(s){return s[key];}),borderColor:color,backgroundColor:color,tension:0.3}; }
        makeChart("trend-chart","line",labels,[ds("点赞","like_count","#0e6e66"),ds("评论","comment_count","#2347b8"),ds("播放","view_count","#17703a")],{plugins:{legend:{position:"bottom"}}});

        // cover card
        const cover = d.cover_feature;
        const cc = document.getElementById("cover-card");
        if(cover){
          const sw = cover.dominant_color ? '<span class="swatch" style="background:'+escapeHtml(cover.dominant_color)+'"></span> ' : "";
          cc.innerHTML = '<div class="kv">'
            + '<span class="k">主色</span><span class="v">'+sw+escapeHtml(cover.dominant_color||"—")+'</span>'
            + '<span class="k">宽高比</span><span class="v">'+escapeHtml(String(cover.aspect_ratio??"—"))+'</span>'
            + '<span class="k">亮度</span><span class="v">'+escapeHtml(String(cover.brightness??"—"))+'</span>'
            + '<span class="k">饱和度</span><span class="v">'+escapeHtml(String(cover.saturation??"—"))+'</span>'
            + '<span class="k">人脸</span><span class="v">'+(cover.has_face?"有":"无")+'</span>'
            + '</div>';
        } else {
          cc.innerHTML = '<p class="empty">未运行封面范式（封面特征在范式分析后写入）。</p>';
        }
        document.getElementById("vd-json").textContent = JSON.stringify(it.video_details||{}, null, 2);
      }).catch(function(e){
        document.getElementById("item-title").textContent = "加载失败";
        document.getElementById("item-meta").innerHTML = '<span class="error-box">'+escapeHtml(e.message)+'</span>';
      });
    })();
    """
    return render_detail_page(
        title="内容条目详情",
        active="home",
        body_html=body,
        extra_js=f"window.__PAGE__ = {_json_blob(bootstrap)};\n{js}",
    )


# ----------------------------------------------------------------- content-decision list


def render_content_decision_list_page() -> str:
    body = """
      <div class="hero">
        <p class="eyebrow">内容决策</p>
        <h1>新账号决策记录</h1>
        <p>每次生成的选题机会池 / 30天日历 / 执行卡都会留存为一条 run。点击进入查看结构化详情与下载报告。</p>
      </div>
      <section class="panel" style="margin-top:18px">
        <h2>最近决策</h2>
        <table class="data">
          <thead><tr><th>账号</th><th>垂类</th><th>生成时间</th><th>平台</th><th>增强</th><th></th></tr></thead>
          <tbody id="runs-tbody"><tr><td colspan="6" class="empty">加载中…</td></tr></tbody>
        </table>
        <div style="margin-top:12px"><button class="btn ghost" id="load-more" data-offset="0">加载更多</button></div>
      </section>
    """
    js = r"""
    (function(){
      function load(off){
        return fetchJSON(`/content-decisions?limit=20&offset=${off}`).then(function(d){
          const tbody = document.getElementById("runs-tbody");
          if(off===0) tbody.innerHTML = "";
          const runs = d.runs || [];
          if(!runs.length && off===0){ tbody.innerHTML = '<tr><td colspan="6" class="empty">还没有决策记录，先在主页「新账号决策」tab 生成一份。</td></tr>'; return; }
          runs.forEach(function(r){
            const tr = document.createElement("tr");
            tr.innerHTML = '<td>'+escapeHtml(r.account_name||"—")+'</td>'
              + '<td>'+escapeHtml(r.vertical||"—")+'</td>'
              + '<td>'+escapeHtml((r.generated_at||"").replace("T"," ").slice(0,19))+'</td>'
              + '<td>'+(r.platforms||[]).map(escapeHtml).join("、")+'</td>'
              + '<td>'+(r.enhanced?'<span class="chip acc">LLM</span>':'<span class="chip">模板</span>')+'</td>'
              + '<td><a class="btn" href="/content-decisions/'+encodeURIComponent(r.run_id)+'/view">查看</a></td>';
            tbody.appendChild(tr);
          });
        });
      }
      load(0).catch(function(e){
        document.getElementById("runs-tbody").innerHTML = '<tr><td colspan="6" class="error-box">'+escapeHtml(e.message)+'</td></tr>';
      });
      document.getElementById("load-more").addEventListener("click", function(){
        const btn=this; const off=parseInt(btn.dataset.offset||"0",10)+20;
        load(off).then(function(){ btn.dataset.offset=String(off); });
      });
    })();
    """
    return render_detail_page(title="内容决策记录", active="decisions", body_html=body, extra_js=js)


# ----------------------------------------------------------------- content-decision detail


def render_content_decision_detail_page(run_id: str) -> str:
    body = """
      <div class="hero">
        <p class="eyebrow">内容决策详情</p>
        <h1 id="run-title">加载中…</h1>
        <div class="meta-row" id="run-meta"></div>
        <div style="margin-top:14px"><a class="btn" id="dl-btn" href="#">下载报告</a></div>
      </div>

      <section class="panel" style="margin-top:18px">
        <h2>选题得分</h2>
        <div class="chart-wrap" style="min-height:220px"><canvas id="score-chart" height="220"></canvas></div>
      </section>

      <section class="panel" style="margin-top:16px">
        <h2>选题机会池</h2>
        <table class="data" id="opp-table">
          <thead><tr><th>选题</th><th>支柱</th><th>得分</th><th>评分明细</th><th>推荐理由</th><th>证据</th></tr></thead>
          <tbody></tbody>
        </table>
      </section>

      <section class="panel" style="margin-top:16px">
        <h2>30天内容日历</h2>
        <div class="cal-grid" id="cal-grid"></div>
      </section>

      <section class="panel" style="margin-top:16px">
        <h2>单条执行卡</h2>
        <div id="briefs"></div>
      </section>

      <section class="panel" style="margin-top:16px">
        <h2>报告正文（Markdown）</h2>
        <details class="acc"><summary>展开</summary><div class="body" id="report-md"></div></details>
      </section>
    """
    bootstrap = {"run_id": run_id}
    js = r"""
    (function(){
      const meta = window.__PAGE__;
      fetchJSON(`/content-decisions/${meta.run_id}`).then(function(d){
        const title = d.account_name + " · " + (d.vertical||"");
        document.getElementById("run-title").textContent = title;
        document.getElementById("run-meta").innerHTML = [
          (d.generated_at||"").replace("T"," ").slice(0,19),
          (d.platforms||[]).join("、"),
          d.enhanced ? '<span class="chip acc">LLM 打磨</span>' : '<span class="chip">模板</span>'
        ].join(" · ");
        const reportName = d.report_name;
        if(reportName) document.getElementById("dl-btn").href = "/reports/"+encodeURIComponent(reportName)+"/download";

        // score chart
        const ops = d.opportunities || [];
        makeChart("score-chart","bar",ops.map(function(o){return o.topic_name;}),[{label:"得分",data:ops.map(function(o){return o.score;}),backgroundColor:"#0e6e66"}],{indexAxis:"y",plugins:{legend:{display:false}}});

        // opportunities table
        const ot = document.querySelector("#opp-table tbody");
        const platform = (d.platforms||["douyin"])[0] || "douyin";
        ot.innerHTML = ops.length ? ops.map(function(o){
          const bk = o.score_breakdown || {};
          const bars = Object.keys(bk).filter(function(k){return k!=="total";}).map(function(k){
            const v = bk[k]||0; return '<div class="bar-row"><span>'+escapeHtml(k)+'</span><div class="bar-track"><div class="bar-fill" style="width:'+Math.min(100,Math.max(2,v*10))+'%"></div></div><span>'+v.toFixed(1)+'</span></div>';
          }).join("");
          const ev = (o.evidence_ids||[]).map(function(cid){return '<a class="row-link" href="/content-items/'+encodeURIComponent(platform)+'/'+encodeURIComponent(cid)+'/view">'+escapeHtml(cid.slice(0,12))+'</a>';}).join("、");
          return '<tr><td><b>'+escapeHtml(o.topic_name)+'</b></td><td>'+escapeHtml(o.pillar||"—")+'</td><td>'+o.score.toFixed(1)+'</td><td>'+bars+'</td><td>'+escapeHtml(o.rationale||"—")+'</td><td>'+ev+'</td></tr>';
        }).join("") : '<tr><td colspan="6" class="empty">无</td></tr>';

        // calendar grid
        const cal = d.calendar || [];
        const colors = {test:"obj-test",amplify:"obj-amplify",differentiate:"obj-differentiate",stabilize:"obj-stabilize"};
        document.getElementById("cal-grid").innerHTML = cal.length ? cal.map(function(c){
          return '<div class="cal-cell"><div class="day">D'+c.day+'</div>'
            + '<div>'+escapeHtml((c.suggested_title||"").slice(0,24))+'</div>'
            + '<span class="chip '+(colors[c.objective]||"obj-stabilize")+'">'+escapeHtml(c.objective)+'</span></div>';
        }).join("") : '<p class="empty">无日历</p>';

        // execution briefs
        const briefs = d.execution_briefs || [];
        document.getElementById("briefs").innerHTML = briefs.length ? briefs.map(function(b){
          const titles = (b.title_options||[]).map(function(t,i){return '<li>'+escapeHtml(t)+' <button class="copy-btn" onclick="copyText('+JSON.stringify(t)+', this)">复制</button></li>';}).join("");
          const refs = (b.benchmark_references||[]).map(escapeHtml).join("；");
          return '<details class="acc"><summary>'+escapeHtml(b.topic_id)+' · '+escapeHtml((b.opening_hook||"").slice(0,30))+'</summary>'
            + '<div class="body">'
            + '<p><b>钩子：</b>'+escapeHtml(b.opening_hook||"—")+'</p>'
            + '<p><b>封面方向：</b>'+escapeHtml(b.cover_direction||"—")+'</p>'
            + '<p><b>标题选项：</b></p><ul class="plain">'+(titles||"<li>—</li>")+'</ul>'
            + '<p><b>结构：</b>'+(b.structure||[]).map(escapeHtml).join(" → ")+'</p>'
            + '<p><b>对标参考：</b>'+escapeHtml(refs||"—")+'</p>'
            + '<p><b>避免照抄：</b>'+escapeHtml(b.avoid_copying||"—")+'</p>'
            + '</div></details>';
        }).join("") : '<p class="empty">无执行卡</p>';
      }).catch(function(e){
        document.getElementById("run-title").textContent = "加载失败";
        document.querySelector(".hero").insertAdjacentHTML("beforeend", '<p class="error-box">'+escapeHtml(e.message)+'</p>');
      });

      // report markdown (loaded separately so the main view paints first)
      fetchJSON(`/content-decisions/${meta.run_id}/report`).then(function(d){
        const el = document.getElementById("report-md");
        if(typeof window.marked === "function"){ el.innerHTML = window.marked.parse(d.body||""); }
        else { el.textContent = d.body || ""; }
      }).catch(function(){ document.getElementById("report-md").textContent = "报告加载失败"; });
    })();
    """
    return render_detail_page(
        title="内容决策详情",
        active="decisions",
        body_html=body,
        extra_js=f"window.__PAGE__ = {_json_blob(bootstrap)};\n{js}",
    )


# ----------------------------------------------------------------- paradigm view


def render_paradigm_view_page(
    creator_id: str | None = None,
    platform: str | None = None,
    paradigm_type: str | None = None,
) -> str:
    body = """
      <div class="hero">
        <p class="eyebrow">范式分析</p>
        <h1>创作者范式查看器</h1>
        <p>选择创作者与范式类型，查看已持久化的分析结果；或直接运行一次新的范式分析。</p>
      </div>

      <section class="panel" style="margin-top:18px">
        <h2>选择与运行</h2>
        <form class="inline" id="paradigm-form">
          <label>创作者
            <select name="creator_id" id="creator-select"><option value="">加载中…</option></select>
          </label>
          <label>范式类型
            <select name="paradigm_type" id="type-select">
              <option value="hook">hook（标题钩子）</option>
              <option value="cover">cover（封面）</option>
              <option value="title">title（标题结构）</option>
              <option value="compare">compare（跨账号对比）</option>
            </select>
          </label>
          <div style="display:flex;gap:10px;align-items:center">
            <button type="submit" class="primary btn" name="action" value="view">查看结果</button>
            <button type="button" class="btn ghost" id="analyze-btn">运行范式分析</button>
            <span class="status-badge" id="analyze-status" style="background:rgba(23,23,26,0.08);padding:5px 10px;border-radius:999px;font-size:12px">空闲</span>
          </div>
          <div class="field-error" id="err" style="color:var(--err);font-size:12px;min-height:1px"></div>
        </form>
      </section>

      <section class="panel" style="margin-top:16px">
        <h2>最近分析过的创作者</h2>
        <div id="recent-chips"><p class="empty">加载中…</p></div>
      </section>

      <section class="panel" style="margin-top:16px">
        <h2>结果</h2>
        <div id="result"><p class="empty">选择创作者与范式类型后查看。</p></div>
      </section>
    """
    bootstrap = {
        "creator_id": creator_id or "",
        "platform": platform or "",
        "paradigm_type": paradigm_type or "hook",
    }
    js = r"""
    (function(){
      const init = window.__PAGE__;
      const typeSelect = document.getElementById("type-select");
      const creatorSelect = document.getElementById("creator-select");
      const result = document.getElementById("result");
      const errEl = document.getElementById("err");
      const statusEl = document.getElementById("analyze-status");
      if(init.paradigm_type) typeSelect.value = init.paradigm_type;

      // load creators
      fetchJSON("/creators?limit=100").then(function(d){
        const opts = (d.creators||[]).map(function(c){return '<option value="'+escapeHtml(c.platform)+"|"+escapeHtml(c.creator_id)+'">'+escapeHtml(c.nickname||c.creator_id)+" ("+escapeHtml(c.platform)+")</option>";});
        creatorSelect.innerHTML = opts.join("") || '<option value="">暂无创作者，先导入数据</option>';
        if(init.creator_id && init.platform){
          const val = init.platform+"|"+init.creator_id;
          if(Array.from(creatorSelect.options).some(function(o){return o.value===val;})) creatorSelect.value = val;
        }
      });

      // recent paradigm chips
      fetchJSON("/paradigms?limit=20").then(function(d){
        const seen = {}; const chips = [];
        (d.paradigms||[]).forEach(function(p){
          const key = p.platform+"|"+p.creator_id;
          if(seen[key]) return; seen[key]=true;
          chips.push('<a class="chip" href="/paradigms/view?creator_id='+encodeURIComponent(p.creator_id)+"&platform="+encodeURIComponent(p.platform)+'&paradigm_type='+encodeURIComponent(p.paradigm_type)+'">'+escapeHtml(p.creator_id)+" · "+escapeHtml(p.paradigm_type)+'</a>');
        });
        document.getElementById("recent-chips").innerHTML = chips.length ? chips.join("") : '<p class="empty">还没有范式记录</p>';
      });

      function selected(){
        const v = creatorSelect.value; if(!v) return null;
        const parts = v.split("|"); return {platform:parts[0], creator_id:parts.slice(1).join("|")};
      }

      function viewResults(){
        const s = selected(); if(!s){ errEl.textContent = "请先选择创作者。"; return; }
        errEl.textContent = "";
        const pt = typeSelect.value;
        result.innerHTML = '<p class="empty">加载中…</p>';
        fetchJSON(`/paradigms?creator_id=${encodeURIComponent(s.creator_id)}&platform=${encodeURIComponent(s.platform)}&paradigm_type=${pt}&limit=5`).then(function(d){
          const rows = d.paradigms||[];
          if(!rows.length){ result.innerHTML = '<p class="empty">尚无 '+escapeHtml(pt)+' 范式记录，点击「运行范式分析」生成。</p>'; return; }
          renderParadigm(pt, rows[0]);
        }).catch(function(e){ result.innerHTML = '<p class="error-box">'+escapeHtml(e.message)+'</p>'; });
      }

      function renderParadigm(pt, row){
        const data = row.paradigm_data || {};
        if(pt==="hook"){
          const dist = data.distribution || {};
          const labels = Object.keys(dist);
          result.innerHTML = '<h3>'+escapeHtml(row.creator_id)+' · hook</h3>'
            + '<div class="chart-wrap" style="min-height:220px"><canvas id="pv-chart" height="220"></canvas></div>'
            + '<p class="muted">主导钩子：'+escapeHtml(data.dominant_type||"—")+'（共 '+(data.total||0)+' 条）</p>';
          makeChart("pv-chart","doughnut",labels,[{label:"钩子",data:labels.map(function(k){return dist[k].count||0;}),backgroundColor:["#0e6e66","#2347b8","#17703a","#9a4a0b","#6a6a72"]}]);
        } else if(pt==="title"){
          const ps = data.paradigms || [];
          result.innerHTML = '<h3>'+escapeHtml(data.creator||row.creator_id)+' · title</h3>'
            + '<p class="muted">'+escapeHtml(data.overall_style||"")+'</p>'
            + ps.map(function(p,i){return '<details class="acc"><summary>'+escapeHtml(p.name||("范式"+(i+1)))+'</summary><div class="body">'
              + '<p><b>模板：</b>'+escapeHtml(p.template||"—")+'</p>'
              + '<p><b>频率：</b>'+escapeHtml(p.frequency||"—")+'</p>'
              + '<p><b>为什么有效：</b>'+escapeHtml(p.why_effective||"—")+'</p>'
              + '<p><b>案例：</b></p><ul class="plain">'+(p.examples||[]).map(function(t){return "<li>"+escapeHtml(t)+"</li>";}).join("")+'</ul>'
              + '</div></details>';}).join("")
            || '<p class="empty">'+escapeHtml(data.reason||"无范式")+'</p>';
        } else if(pt==="cover"){
          const color = (data.color||{}).top;
          result.innerHTML = '<h3>'+escapeHtml(row.creator_id)+' · cover</h3>'
            + '<div class="kv">'
            + '<span class="k">主色</span><span class="v">'+(color?'<span class="swatch" style="background:'+escapeHtml(color)+'"></span> ':'')+escapeHtml(color||"—")+'</span>'
            + '<span class="k">宽高比均值</span><span class="v">'+escapeHtml(String((data.aspect_ratio||{}).mean??"—"))+'</span>'
            + '<span class="k">亮度均值</span><span class="v">'+escapeHtml(String((data.brightness||{}).mean??"—"))+'</span>'
            + '<span class="k">饱和度均值</span><span class="v">'+escapeHtml(String((data.saturation||{}).mean??"—"))+'</span>'
            + '</div>'
            + '<p class="muted">'+escapeHtml(data.note||"")+'</p>';
        } else {
          result.innerHTML = '<pre style="font-size:12px;white-space:pre-wrap">'+escapeHtml(JSON.stringify(data,null,2))+'</pre>';
        }
      }

      document.getElementById("paradigm-form").addEventListener("submit", function(e){
        e.preventDefault(); if(e.submitter && e.submitter.value==="view") viewResults();
      });
      document.getElementById("analyze-btn").addEventListener("click", function(){
        const s = selected(); if(!s){ errEl.textContent = "请先选择创作者。"; return; }
        errEl.textContent = "";
        statusEl.textContent = "运行中…";
        const body = {platform:s.platform, creator_id:s.creator_id, run_cover:true, run_title:true, limit:500};
        fetch("/paradigms/analyze",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)}).then(function(r){
          return r.json().then(function(d){ if(!r.ok) throw new Error(d.detail||("失败 "+r.status)); return d; });
        }).then(function(d){
          statusEl.textContent = "完成";
          viewResults();
        }).catch(function(e){ statusEl.textContent="失败"; errEl.textContent = String(e.message); });
      });

      if(init.creator_id) viewResults();
    })();
    """
    return render_detail_page(
        title="范式分析",
        active="paradigms",
        body_html=body,
        extra_js=f"window.__PAGE__ = {_json_blob(bootstrap)};\n{js}",
    )
