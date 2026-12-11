"""Human-readable labels for task types, statuses and pipeline stages.

These are the single source for both the server-rendered pages
(``formatters``) and the browser state machine (``scripts`` reads them from
``window.__LABELS__``). Labels are written in Chinese, the source locale.
The English UI comes from the i18n dictionary (``ui/i18n.py``), which
``tests/test_ui_i18n.py`` checks covers every label below.
"""

TASK_STATUS_LABELS: dict[str, str] = {
    "idle": "空闲",
    "submitting": "提交中",
    "accepted": "排队中",
    "queued": "排队中",
    "running": "执行中",
    "paused": "已暂停",
    "succeeded": "已完成",
    "failed": "失败",
    "cancelled": "已取消",
    "stale": "已过期",
}

TASK_TYPE_LABELS: dict[str, str] = {
    "daily_job": "每日对标任务",
    "content_decision": "新账号决策",
    "multimodal_analysis": "多模态分析",
    "manual_collect": "手动采集",
    "local_video_analysis": "本地视频拆解",
    "cover_paradigm_analysis": "封面范式分析",
    "json_import": "JSON 导入",
}

STAGE_LABELS: dict[str, str] = {
    "validating": "校验输入",
    "normalizing": "整理数据",
    "collecting": "采集数据",
    "loading_content": "读取内容",
    "preparing_media": "准备素材",
    "calling_model": "调用模型",
    "analyzing": "分析中",
    "enhancing": "润色结果",
    "saving_results": "保存结果",
    "writing_report": "生成报告",
    "encoding_video": "编码视频",
    "running": "执行中",
    "completed": "已完成",
    "cancelled": "已取消",
}


def stage_label(stage: str | None) -> str:
    if not stage:
        return "—"
    return STAGE_LABELS.get(stage, stage)
