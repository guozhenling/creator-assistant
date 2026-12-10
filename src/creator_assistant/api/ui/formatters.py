from collections.abc import Iterable
import re

PLATFORM_LABELS = {
    "douyin": "抖音",
    "xiaohongshu": "小红书",
    "youtube": "YouTube",
}

TASK_STATUS_LABELS = {
    "idle": "空闲",
    "submitting": "提交中",
    "accepted": "排队中",
    "queued": "排队中",
    "running": "执行中",
    "succeeded": "已完成",
    "failed": "失败",
    "stale": "已过期",
}

TASK_TYPE_LABELS = {
    "daily_job": "每日对标任务",
    "content_decision": "新账号决策",
    "multimodal_analysis": "多模态拆解",
    "manual_collect": "手动采集",
    "local_video_analysis": "本地视频拆解",
    "cover_paradigm_analysis": "封面范式分析",
}

REPORT_TYPE_LABELS = {
    "daily": "每日对标报告",
    "import": "导入报告",
    "content_decision": "新账号内容决策",
    "local_video": "本地视频拆解报告",
    "cover_paradigm": "封面范式分析报告",
    "legacy": "历史报告",
}

PROMPT_LABELS = {
    "video_prompt": "视频生成提示词",
    "negative_prompt": "反向约束",
    "bgm_prompt": "BGM 提示词",
    "character_prompt": "人物/出镜人设提示词",
    "cover_prompt": "封面提示词",
    "voiceover_prompt": "口播/文案提示词",
}

_UNSAFE_FILENAME_CHARS = re.compile(r'[\\/:"*?<>|]+')
_WHITESPACE = re.compile(r"\s+")


def platform_label(platform: str) -> str:
    return PLATFORM_LABELS.get(platform, platform)


def task_status_label(status: str) -> str:
    return TASK_STATUS_LABELS.get(status, status)


def task_type_label(task_type: str) -> str:
    return TASK_TYPE_LABELS.get(task_type, task_type)


def report_type_label(report_type: str) -> str:
    return REPORT_TYPE_LABELS.get(report_type, report_type)


def prompt_label(prompt_type: str) -> str:
    return PROMPT_LABELS.get(prompt_type, prompt_type)


def safe_filename_part(value: str, max_length: int = 40) -> str:
    cleaned = _UNSAFE_FILENAME_CHARS.sub("", str(value or ""))
    cleaned = _WHITESPACE.sub("_", cleaned.strip())
    cleaned = cleaned.strip("._-")
    if not cleaned:
        cleaned = "未命名"
    return cleaned[:max_length]


def join_labels(values: Iterable[str]) -> str:
    return "".join(str(value) for value in values if str(value or "").strip())
