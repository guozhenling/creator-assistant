"""Video asset package page: ``/video-assets/view``."""

from html import escape

from creator_assistant.api.ui.components import render_empty_state
from creator_assistant.api.ui.formatters import prompt_label
from creator_assistant.api.ui.layout import render_app_shell
from creator_assistant.api.ui.prompt_blocks import render_prompt_block
from creator_assistant.api.ui.timeline import render_storyboard_timeline


def _bundle_text(package: dict) -> str:
    prompts = package.get("prompts") or {}
    parts = [
        f"# {package.get('title') or '视频资产包'}",
        "",
        "## 复刻策略摘要",
        str(package.get("summary") or "暂无摘要。"),
        "",
    ]
    for key in [
        "cover_prompt",
        "video_prompt",
        "voiceover_prompt",
        "bgm_prompt",
        "character_prompt",
        "negative_prompt",
    ]:
        if prompts.get(key):
            parts.extend([f"## {prompt_label(key)}", str(prompts[key]), ""])
    return "\n".join(parts)


def _asset_package(package: dict) -> str:
    title = escape(str(package.get("title") or "视频资产包"))
    summary = escape(str(package.get("summary") or "暂无摘要。"))
    prompts = package.get("prompts") or {}
    bundle_text = escape(_bundle_text(package))
    sections = [
        '<section class="panel asset-package">',
        f"<h2>{title}</h2>",
        '<p class="muted">借鉴结构，不复制真人脸、声音、水印、logo、原始文案和镜头序列。</p>',
        '<section class="panel"><h2>复刻策略摘要</h2>',
        f"<p>{summary}</p></section>",
        '<section class="panel"><h2>分镜时间线</h2>',
        render_storyboard_timeline(package.get("storyboard") or []),
        "</section>",
        '<section class="grid-2">',
    ]
    prompt_titles = {
        "cover_prompt": "封面生产方案",
        "bgm_prompt": "BGM/声音方案",
        "character_prompt": "人物/出镜人设",
        "video_prompt": prompt_label("video_prompt"),
        "voiceover_prompt": prompt_label("voiceover_prompt"),
        "negative_prompt": prompt_label("negative_prompt"),
    }
    for key, title_label in prompt_titles.items():
        if prompts.get(key):
            sections.append(render_prompt_block(title_label, str(prompts[key])))
    sections.extend(
        [
            "</section>",
            '<div class="submit-row"><button type="button" class="btn primary" '
            f'data-copy-text="{bundle_text}">复制整套资产包</button></div>',
            "</section>",
        ]
    )
    return "".join(sections)


def render_video_assets_page(payload: dict) -> str:
    asset_packages = payload.get("asset_packages") or []
    intro = (
        '<section class="panel"><h2>视频资产包</h2>'
        '<p class="muted">把本地视频拆解、多模态分析或新账号决策结果，整理成可以复制到视频生成工具里的分镜、封面、BGM、人物和提示词资产。</p>'
        "</section>"
    )
    if not asset_packages:
        body = intro + render_empty_state(
            "还没有视频资产包",
            "你可以先上传本地视频做拆解，或在分析工作台运行多模态拆解，也可以从新账号决策生成执行卡。",
            [
                ("去本地视频拆解", "/local-video/view"),
                ("去分析工作台", "/analysis/view"),
                ("去新账号决策", "/content-decisions/view"),
            ],
        )
    else:
        body = intro + "".join(_asset_package(package) for package in asset_packages)
    return render_app_shell(
        active="video_assets",
        title="视频资产包",
        subtitle="把分析和决策结果转成可复制、可改编、可导出的创作资产。",
        body_html=body,
        payload=payload,
    )
