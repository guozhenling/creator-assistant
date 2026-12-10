"""标题钩子范式（rule-based title opening structure）.

NOTE: 当前为「标题钩子」——从发布文案 ``title`` (= 抖音 ``desc``) 的开头结构提取，
而非视频开头 3-15s 的真正钩子。抖音 API 不返回视频内容文本，真正的视频钩子需
视频下载 + ASR 才有数据源。接入 ASR 后此 agent 升级为视频钩子。

钩子类型（按开头句式分类）：
- address:    称谓开头，如 "峰哥:" / "同学们" / "@xxx"
- emotion:    情绪感叹开头，如 "谁懂啊！" / "重磅❗️" / "震惊"
- question:   提问开头，如 "峰哥峰哥，女主播应该怎么追？"
- number:     数字开头，如 "57场面试后" / "8个"
- statement:  事件陈述开头（兜底）
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import re

HOOK_TYPES = ("address", "emotion", "question", "number", "statement")


@dataclass
class HookLabel:
    hook_type: str
    opener: str  # 触发匹配的开头片段，用于人工核对


# 称谓开头：中文称谓 + 冒号/逗号，或 @ 提及
_ADDRESS_PATTERNS = [
    re.compile(r"^(.{1,8}?)[:：]"),  # 峰哥: / 老师：
    re.compile(r"^@[\w\-]+"),  # @峰哥小迷弟
    re.compile(r"^(峰哥|老师|同学|兄弟|家人们|宝子们|朋友们)"),
]
# 情绪感叹：感叹号、emoji-heavy、强情绪词
# (?![@#]) 排除 @ 提及和 # 话题标签——它们由 address/number 兜底，不该当情绪
_EMOTION_PATTERNS = [
    re.compile(r"^[!！]"),
    re.compile(r"^(\S)[!！]"),  # 单字+感叹
    re.compile(r"^(谁懂啊|重磅|震惊|绝了|离谱|太炸了|救命|破防|笑死|无语|气死|绝绝子)"),
    re.compile(r"^(?![@#])[^一-龥\w\s]{1,4}"),  # 开头连续 emoji/符号（排除 @#）
]
# 提问：含问号或疑问词
_QUESTION_PATTERNS = [
    re.compile(r"[?？]"),
    re.compile(r"^(怎么|为什么|如何|是不是|是不是该|难道|凭什么|为啥|啥)"),
]
# 数字开头：阿拉伯数字或中文数字 + 量词/单位
_NUMBER_PATTERNS = [
    re.compile(r"^\d+"),
    re.compile(r"^[一二三四五六七八九十百千万亿]+(?:[场个条件步招种个]|\d)"),
]

_AT_MENTION = re.compile(r"^@[\w\-]+")


def label_hook(title: str) -> HookLabel:
    """Classify the opening hook of a single title. Falls back to 'statement'."""
    t = (title or "").strip()
    if not t:
        return HookLabel("statement", "")

    # @mention 最优先：明确的称谓提及信号，且避免被 emotion 的符号 pattern 误吞
    m = _AT_MENTION.match(t)
    if m:
        return HookLabel("address", m.group(0))

    for pat in _EMOTION_PATTERNS:
        m = pat.match(t)
        if m:
            return HookLabel("emotion", m.group(0))

    # 问号是强信号：带问号优先归 question（即便开头是称谓，如"峰哥，怎么追？"）
    for pat in _QUESTION_PATTERNS:
        m = pat.search(t[:24])
        if m:
            return HookLabel("question", m.group(0))

    for pat in _ADDRESS_PATTERNS:
        m = pat.match(t)
        if m:
            return HookLabel("address", m.group(0))

    for pat in _NUMBER_PATTERNS:
        m = pat.match(t)
        if m:
            return HookLabel("number", m.group(0))

    return HookLabel("statement", t[:12])


def analyze_hook_paradigm(items: list[dict]) -> dict:
    """Aggregate hook-type distribution for a creator's content items.

    ``items`` is a list of normalized content item dicts (must have ``title``).
    Returns a dict with per-type count/share/examples, plus the dominant hook.
    """
    if not items:
        return {
            "note": "标题钩子（v1，发布文案开头结构；非视频钩子，ASR 接入后升级）",
            "total": 0,
            "distribution": {},
            "dominant_type": None,
            "examples": {},
        }

    labels = [(it.get("title") or "", label_hook(it.get("title") or "")) for it in items]
    counter: Counter[str] = Counter()
    examples: dict[str, list[str]] = {t: [] for t in HOOK_TYPES}

    for title, lbl in labels:
        counter[lbl.hook_type] += 1
        if len(examples[lbl.hook_type]) < 3 and title:
            examples[lbl.hook_type].append({"title": title[:120], "opener": lbl.opener})

    total = len(labels)
    distribution = {
        t: {"count": counter.get(t, 0), "share": round(counter.get(t, 0) / total, 3)}
        for t in HOOK_TYPES
        if counter.get(t, 0) > 0
    }
    dominant = counter.most_common(1)[0][0] if counter else None

    return {
        "note": "标题钩子（v1，发布文案开头结构；非视频钩子，ASR 接入后升级）",
        "total": total,
        "distribution": distribution,
        "dominant_type": dominant,
        "examples": examples,
    }
