"""标题范式（LLM-归纳高赞标题结构范式）.

Takes a creator's top-liked titles (top 30% by like_count, capped) and asks the
LLM to归纳出 3-5 个反复出现的标题结构范式。每个范式含：句式模板 / 出现频率 /
典型案例 / 为什么有效。

Depends on ``creator_assistant.llm.client`` (OpenAI-compatible proxy). The LLM call is
isolated in ``analyze_title_paradigm`` so it is mockable in tests.
"""

from __future__ import annotations

import json
from typing import Any

from creator_assistant.llm.client import LLMError, chat_json

_TOP_RATIO = 0.3
_MAX_TITLES = 25
_MIN_TITLES = 3

_SYSTEM_PROMPT = (
    "你是内容平台竞争情报分析师（抖音/小红书/YouTube 等短视频与图文平台）。"
    "你的任务：分析一个创作者的高赞作品标题，"
    "归纳出 3-5 个反复出现的【标题结构范式】（不是内容主题，而是句式/结构套路）。"
    "严格只返回 JSON，不要任何解释文字。"
)

_USER_TEMPLATE = """创作者：{nickname}
高赞标题列表（{n} 条，按点赞降序，含点赞数）：
{titles_block}

请归纳出该创作者的 3-5 个标题结构范式。严格返回如下 JSON 结构（不要 markdown 代码块，不要多余文字）：
{{
  "creator": "{nickname}",
  "total_analyzed": {n},
  "paradigms": [
    {{
      "name": "范式名（如『称谓提问式』）",
      "template": "句式模板（用 {{主体}}/{{事件}}/{{情绪}} 等占位）",
      "frequency": "出现次数或占比描述",
      "why_effective": "为什么这种结构能抓人（一句话）",
      "examples": ["对应的真实标题1", "对应的真实标题2"]
    }}
  ],
  "overall_style": "一句话总结该创作者的标题整体风格"
}}
"""


def select_top_titles(items: list[dict], ratio: float = _TOP_RATIO, cap: int = _MAX_TITLES) -> list[dict]:
    """Pick the top-liked items for paradigm induction. Returns sorted desc by like_count."""
    with_likes = [it for it in items if it.get("like_count") is not None]
    with_likes.sort(key=lambda x: x["like_count"], reverse=True)
    n = max(_MIN_TITLES, int(len(with_likes) * ratio))
    return with_likes[:cap] if len(with_likes) > cap else with_likes[:n] if with_likes else []


def analyze_title_paradigm(
    nickname: str,
    items: list[dict],
    *,
    chat_fn=chat_json,
) -> dict[str, Any]:
    """Induce title paradigms from a creator's top-liked items via LLM.

    ``chat_fn`` is injected so tests can mock the LLM call.
    Returns the parsed paradigm dict (creator/total_analyzed/paradigms/overall_style).
    """
    top = select_top_titles(items)
    if len(top) < _MIN_TITLES:
        return {
            "creator": nickname,
            "total_analyzed": len(top),
            "skipped": True,
            "reason": f"高赞标题不足 {_MIN_TITLES} 条，跳过范式归纳",
        }

    titles_block = "\n".join(f"- （{it.get('like_count', 0)}赞）{it.get('title', '')}".strip() for it in top)
    user_msg = _USER_TEMPLATE.format(
        nickname=nickname or "(未知)",
        n=len(top),
        titles_block=titles_block,
    )

    try:
        result = chat_fn(
            [
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": user_msg},
            ],
            max_tokens=4000,
        )
    except LLMError as exc:
        return {
            "creator": nickname,
            "total_analyzed": len(top),
            "skipped": True,
            "reason": f"LLM 调用失败：{exc}",
        }

    # Ensure required shape even if the model drifted
    if not isinstance(result, dict):
        return {
            "creator": nickname,
            "total_analyzed": len(top),
            "skipped": True,
            "reason": f"LLM 返回非对象：{json.dumps(result, ensure_ascii=False)[:200]}",
        }
    result.setdefault("creator", nickname)
    result.setdefault("total_analyzed", len(top))
    result.setdefault("paradigms", [])
    result.setdefault("overall_style", None)
    return result
