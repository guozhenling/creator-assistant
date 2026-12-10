"""Task center page: ``/tasks/view``.

The full observation layer (status card + event log + result box) plus the
Daily Job form. This is where the heavy task runner lives in the App Shell;
the global task drawer on other pages is a thinner summary. Because this
page renders its own ``[data-event-log]`` / ``[data-result-box]`` /
``[data-status-card]`` anchors, the shared state machine writes the same
state here as it does into the drawer — only one set is "live" depending on
which page is open, but both use the same DOM hooks.

The drawer is suppressed on this page (``task_drawer=False``) so it doesn't
duplicate the larger observation layer.
"""

from html import escape

from creator_assistant.api.ui.components import render_benchmark_group_picker, render_platform_choices
from creator_assistant.api.ui.layout import render_app_shell


def _daily_job_form(default_report_dir: str) -> str:
    return (
        '<section class="panel"><h2>每日对标任务</h2>'
        '<p class="muted">按 benchmark 分组驱动每日采集、入库与报告导出。</p>'
        '<form class="inline task-form" data-task-form data-endpoint="/workbench/tasks/daily-job">'
        + render_platform_choices(name="platforms", values=["douyin", "xiaohongshu", "youtube"])
        + render_benchmark_group_picker(name="benchmark_group_ids", mode="multiple", label="选择对标分组")
        + f'<label>报告输出目录 <input name="report_dir" value="{escape(default_report_dir)}" /></label>'
        '<div class="field-error" data-field-error></div>'
        '<div class="submit-row"><button type="submit" class="primary btn" data-submit>执行每日对标任务</button>'
        '<span class="status-badge" data-status-badge>空闲</span></div>'
        "</form></section>"
    )


def _observation_layer() -> str:
    return (
        '<section class="grid-2">'
        '<section class="panel" data-task-status-card><h2>任务状态</h2>'
        '<div class="status-grid">'
        '<div class="status-item"><span class="k">类型</span><span class="v" data-k="task_type">—</span></div>'
        '<div class="status-item"><span class="k">状态</span><span class="v" data-k="status">空闲</span></div>'
        '<div class="status-item"><span class="k">阶段</span><span class="v" data-k="stage">—</span></div>'
        '<div class="status-item"><span class="k">最近更新</span><span class="v" data-k="updated_at">—</span></div>'
        '<div class="status-item"><span class="k">进度</span><span class="v" data-k="progress_message">提交任务后状态会出现在这里。</span></div>'
        '<div class="status-item"><span class="k">警告</span><span class="v" data-k="warnings">0</span></div>'
        "</div></section>"
        '<section class="panel"><h2>结果与产物</h2><div class="result-box" data-result-box>'
        '<p class="hint">任务完成后，报告路径和入库摘要会显示在这里；失败时给出可操作的下一步建议。</p>'
        "</div></section>"
        "</section>"
        '<section class="panel"><h2>实时事件日志</h2>'
        '<div class="event-log" data-event-log><div class="empty">还没有事件。提交任务后执行过程会实时显示。</div></div>'
        "</section>"
    )


def render_task_center_page(payload: dict) -> str:
    default_report_dir = str(payload.get("default_report_dir") or "")
    body = _daily_job_form(default_report_dir) + _observation_layer()
    return render_app_shell(
        active="tasks",
        title="任务中心",
        subtitle="追踪运行中、已完成和失败的后台任务。",
        body_html=body,
        payload=payload,
        task_drawer=False,
    )
