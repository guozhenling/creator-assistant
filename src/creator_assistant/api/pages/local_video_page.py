"""Server-rendered local video analysis page: ``/local-video/view``.

Upload form (multipart, posting to the workbench task endpoint) + a history
list that loads client-side from ``GET /local-video/analyses`` + a result
area that surfaces the report and copyable prompt sections once a run
completes.
"""

from __future__ import annotations

from creator_assistant.api.ui.layout import render_app_shell


def render_local_video_page(payload: dict) -> str:
    body = """
<section class="panel">
  <h2>本地视频拆解</h2>
  <p class="muted">上传浏览器插件下载的视频，用多模态模型拆解钩子、分镜、画面风格、BGM、留存设计和可复刻 Prompt。仅用于结构改编，不用于照搬原视频。</p>
</section>
<section class="grid-2">
  <section class="panel">
    <h2>上传视频</h2>
    <form class="task-form" data-task-form data-endpoint="/workbench/tasks/local-video-analysis" enctype="multipart/form-data">
      <label>本地视频 <input type="file" name="video_file" accept=".mp4,.mov,.avi,.wmv" required /></label>
      <label>视频标题 <input name="title" placeholder="默认使用文件名" /></label>
      <label>来源平台 <select name="source_platform">
        <option value="">未知</option>
        <option value="douyin">抖音</option>
        <option value="xiaohongshu">小红书</option>
        <option value="tiktok">TikTok</option>
        <option value="youtube">YouTube</option>
      </select></label>
      <label>分析模式 <select name="analysis_mode">
        <option value="full">完整分析</option>
        <option value="structure">结构拆解</option>
        <option value="creative">创作复刻</option>
      </select></label>
      <label>fps <select name="fps">
        <option value="0.5">0.5</option>
        <option value="1">1</option>
        <option value="2" selected>2</option>
        <option value="4">4</option>
      </select></label>
      <label>media_resolution <select name="media_resolution">
        <option value="default" selected>default</option>
        <option value="max">max（更慢、更贵）</option>
      </select></label>
      <label>标签 <input name="tags" placeholder="电影感, 团队亮相, AI短剧" /></label>
      <label>备注 <textarea name="source_note" placeholder="这个视频为什么值得分析？"></textarea></label>
      <label class="checkbox-row"><input type="checkbox" name="generate_assets" checked /> <span>生成分镜 / BGM / 人物 / 视频 Prompt</span></label>
      <label class="checkbox-row"><input type="checkbox" name="retain_video" /> <span>保留本地视频副本</span></label>
      <div class="field-error" data-field-error></div>
      <div class="submit-row">
        <button type="submit" class="primary btn" data-submit>执行视频拆解</button>
        <span class="status-badge" data-status-badge>空闲</span>
      </div>
    </form>
  </section>
  <section class="panel">
    <h2>结果区</h2>
    <p class="muted">完成后可查看报告、复制 Prompt，并在下一阶段保存为视频资产包。</p>
    <div class="prompt-card">
      <h3>复制 Prompt</h3>
      <p class="muted">用于结构改编，不用于照搬原视频。禁止复制真人脸、声音、水印、logo、房间、服装或完整镜头序列。</p>
    </div>
  </section>
</section>
<section class="panel">
  <h2>历史记录</h2>
  <div data-list data-endpoint="/local-video/analyses" data-key="runs"></div>
</section>
"""
    return render_app_shell(
        active="local_video",
        title="本地视频拆解",
        subtitle="从本地视频中提取可复用的内容结构、视觉语言和视频生成资产。",
        body_html=body,
        payload=payload,
    )
