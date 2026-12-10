"""Side nav + top context bar for the workbench App Shell.

The nav is the single source of truth for the app's primary destinations.
``active`` keys off the same strings the page modules pass to
``render_app_shell`` so the current section highlights correctly.
"""

from html import escape

NAV_ITEMS: list[tuple[str, str, str]] = [
    ("overview", "总览", "/"),
    ("accounts", "账号与内容", "/accounts/view"),
    ("analysis", "分析工作台", "/analysis/view"),
    ("decisions", "新账号决策", "/content-decisions/view"),
    ("local_video", "本地视频拆解", "/local-video/view"),
    ("video_assets", "视频资产包", "/video-assets/view"),
    ("reports", "报告中心", "/reports/view"),
    ("model_settings", "模型设置", "/settings/models/view"),
    ("tasks", "任务中心", "/tasks/view"),
]


def render_side_nav(active: str) -> str:
    links: list[str] = []
    for key, label, href in NAV_ITEMS:
        current = ' aria-current="page"' if key == active else ""
        links.append(f'<a class="nav-link" href="{href}"{current}>{escape(label)}</a>')
    return (
        '<aside class="side-nav" data-side-nav>'
        '<div class="brand">内容情报工作台</div>'
        f'<nav class="nav-group">{"".join(links)}</nav>'
        "</aside>"
    )


def render_top_context(title: str, subtitle: str | None = None) -> str:
    subtitle_html = f"<p>{escape(subtitle)}</p>" if subtitle else ""
    return f'<header class="top-context"><h1>{escape(title)}</h1>{subtitle_html}</header>'
