"""Analysis workspace page: ``/analysis/view``.

Owns the two analysis controls the plan calls out — paradigm analysis and
multimodal analysis — both wired through the shared ``data-task-form`` /
``data-endpoint`` hooks in ``ui/scripts.py``. The paradigm form posts to the
existing ``/paradigms/analyze`` endpoint; the multimodal form posts to the
``/workbench/tasks/multimodal-analysis`` workbench task.
"""

from creator_assistant.api.ui.components import (
    render_account_picker,
    render_benchmark_group_picker,
    render_platform_choices,
)
from creator_assistant.api.ui.layout import render_app_shell


def _paradigm_form() -> str:
    return (
        '<section class="panel"><h2>范式分析</h2>'
        '<p class="muted">对已导入内容的标题钩子 / 封面 / 标题结构进行范式提取，结果在范式查看页与创作者详情页查看。</p>'
        '<p class="hint">适合：快速查看某个账号的标题钩子、封面和标题结构范式。</p>'
        '<form class="inline task-form" data-task-form data-endpoint="/paradigms/analyze">'
        '<label>平台 <select name="platform">'
        '<option value="xiaohongshu">小红书</option>'
        '<option value="douyin">抖音</option>'
        '<option value="youtube">YouTube</option>'
        "</select></label>"
        + render_account_picker(name="creator_id", mode="single", label="选择账号", platform_field="platform")
        + '<label class="checkbox-row"><input type="checkbox" name="run_cover" checked /> <span>封面范式</span></label>'
        '<label class="checkbox-row"><input type="checkbox" name="run_title" checked /> <span>标题范式（LLM）</span></label>'
        '<div class="field-error" data-field-error></div>'
        '<div class="submit-row"><button type="submit" class="primary btn" data-submit>运行范式分析</button>'
        '<span class="status-badge" data-status-badge>空闲</span>'
        '<a class="btn ghost" href="/paradigms/view">查看范式结果</a></div>'
        "</form></section>"
    )


def _multimodal_form() -> str:
    return (
        '<section class="panel"><h2>多模态拆解</h2>'
        '<p class="muted">用配置好的多模态模型拆解封面、视频结构、音频风格与视频生成资产包（分镜 / BGM / 人物 / 口播 / 封面提示词 / 视频生成提示词 / 反向约束）。失败会记录为失败，绝不伪造成功。</p>'
        '<p class="hint">适合：拆解某个账号内容的视频结构、封面、音频和可复刻资产。</p>'
        '<form class="inline task-form" data-task-form data-endpoint="/workbench/tasks/multimodal-analysis">'
        '<label>平台 <select name="platform">'
        '<option value="xiaohongshu">小红书</option>'
        '<option value="douyin">抖音</option>'
        '<option value="youtube">YouTube</option>'
        "</select></label>"
        + render_account_picker(name="creator_id", mode="single", label="选择账号", platform_field="platform")
        + '<label>分析数量（1-100）<input type="number" name="limit" value="20" min="1" max="100" /></label>'
        '<label class="checkbox-row"><input type="checkbox" name="generate_assets" checked /> <span>输出视频生成资产包</span></label>'
        '<div class="field-error" data-field-error></div>'
        '<div class="submit-row"><button type="submit" class="primary btn" data-submit>运行多模态分析</button>'
        '<span class="status-badge" data-status-badge>空闲</span></div>'
        "</form></section>"
    )


def _cover_paradigm_form() -> str:
    return (
        '<section class="panel"><h2>封面范式分析</h2>'
        '<p class="muted">按账号或垂类聚合封面语义模板，支持从已采集账号或对标分组批量运行。</p>'
        '<p class="hint">适合：沉淀账号级或垂类级封面模板库，供新账号决策和图片生成使用。</p>'
        '<form class="inline task-form" data-task-form data-endpoint="/workbench/tasks/cover-paradigm-analysis">'
        '<label>分析范围 <select name="scope">'
        '<option value="account">账号</option>'
        '<option value="vertical">垂类</option>'
        "</select></label>"
        + render_platform_choices(name="platforms", values=["douyin"])
        + render_account_picker(name="creator_ids", mode="multiple", label="选择账号", platform_field="platforms")
        + render_benchmark_group_picker(name="benchmark_group_ids", mode="multiple", label="选择对标分组")
        + '<label>垂类 <input name="vertical" placeholder="scope=vertical 时必填" /></label>'
        '<label>每账号样本量 <select name="items_per_creator">'
        '<option value="10">10</option>'
        '<option value="20" selected>20</option>'
        '<option value="50">50</option>'
        "</select></label>"
        '<label>模板数量（1-10）<input type="number" name="template_count" value="5" min="1" max="10" /></label>'
        '<label class="checkbox-row"><input type="checkbox" name="include_metrics" checked /> <span>纳入指标证据</span></label>'
        '<label class="checkbox-row"><input type="checkbox" name="skip_existing" checked /> <span>跳过已分析账号</span></label>'
        '<div class="field-error" data-field-error></div>'
        '<div class="submit-row"><button type="submit" class="primary btn" data-submit>运行封面范式分析</button>'
        '<span class="status-badge" data-status-badge>空闲</span>'
        '<a class="btn ghost" href="/cover-paradigms/view">查看封面范式结果</a></div>'
        "</form></section>"
    )


def render_analysis_page(payload: dict) -> str:
    subnav = (
        '<section class="panel"><h2>分析视图</h2>'
        '<p class="muted">对标概览 / 标题范式 / 封面范式 / 视频结构 / 多模态拆解 / 差异机会</p>'
        "</section>"
    )
    body = (
        subnav
        + '<section class="grid-2">'
        + _paradigm_form()
        + _multimodal_form()
        + _cover_paradigm_form()
        + "</section>"
    )
    return render_app_shell(
        active="analysis",
        title="分析工作台",
        subtitle="从对标内容中提取标题、封面、视频结构、音频和创作资产规律。",
        body_html=body,
        payload=payload,
    )
