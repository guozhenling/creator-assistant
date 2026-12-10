from html import escape

from creator_assistant.api.ui.formatters import platform_label


def render_account_picker(
    *,
    name: str,
    mode: str = "single",
    label: str = "选择账号",
    platform_field: str | None = None,
) -> str:
    platform_attr = f' data-platform-field="{escape(platform_field)}"' if platform_field else ""
    return (
        f'<label class="field-stack">{escape(label)}'
        f'<div class="picker" data-account-picker data-name="{escape(name)}" data-mode="{escape(mode)}"{platform_attr}>'
        f'<input type="hidden" name="{escape(name)}" />'
        '<button type="button" class="picker-trigger" data-picker-trigger>请选择已采集账号</button>'
        '<div class="picker-panel" data-picker-panel hidden>'
        '<input class="picker-search" data-picker-search placeholder="搜索账号名称 / 账号标识" />'
        '<div class="picker-options" data-picker-options><p class="muted">输入关键词搜索已采集账号。</p></div>'
        "</div>"
        '<div class="picker-selected" data-picker-selected></div>'
        '<details class="advanced-field"><summary>高级：手动输入账号 ID</summary>'
        f'<input data-manual-input placeholder="仅排查时使用，会同步到 {escape(name)}" />'
        "</details>"
        "</div></label>"
    )


def render_benchmark_group_picker(*, name: str, mode: str = "multiple", label: str = "选择对标分组") -> str:
    return (
        f'<label class="field-stack">{escape(label)}'
        f'<div class="picker" data-benchmark-group-picker data-name="{escape(name)}" data-mode="{escape(mode)}">'
        f'<input type="hidden" name="{escape(name)}" />'
        '<button type="button" class="picker-trigger" data-picker-trigger>请选择对标分组</button>'
        '<div class="picker-panel" data-picker-panel hidden>'
        '<input class="picker-search" data-picker-search placeholder="搜索分组名称 / 垂类" />'
        '<div class="picker-options" data-picker-options><p class="muted">输入关键词搜索对标分组。</p></div>'
        "</div>"
        '<div class="picker-selected" data-picker-selected></div>'
        '<details class="advanced-field"><summary>高级：手动输入分组编号</summary>'
        f'<input data-manual-input placeholder="例如 1,2，会同步到 {escape(name)}" />'
        "</details>"
        "</div></label>"
    )


def render_platform_choices(*, name: str, values: list[str] | None = None, multiple: bool = True) -> str:
    selected = set(values or ["douyin", "xiaohongshu", "youtube"])
    input_type = "checkbox" if multiple else "radio"
    options: list[str] = []
    for platform in ["douyin", "xiaohongshu", "youtube"]:
        checked = " checked" if platform in selected else ""
        options.append(
            f'<label class="choice-chip"><input type="{input_type}" value="{platform}"{checked} />'
            f"<span>{escape(platform_label(platform))}</span></label>"
        )
    return (
        f'<div class="field-stack"><span>平台</span><div data-platform-choices data-name="{escape(name)}" data-multiple="{str(multiple).lower()}">'
        f'<input type="hidden" name="{escape(name)}" value="{escape(",".join(selected))}" />'
        f'<div class="choice-row">{"".join(options)}</div>'
        "</div></div>"
    )


def render_empty_state(title: str, body: str, actions: list[tuple[str, str]] | None = None) -> str:
    links = "".join(
        f'<a class="btn ghost" href="{escape(href)}">{escape(label)}</a>' for label, href in (actions or [])
    )
    return (
        '<div class="empty-state">'
        f"<h3>{escape(title)}</h3>"
        f'<p class="muted">{escape(body)}</p>'
        f'<div class="submit-row">{links}</div>'
        "</div>"
    )
