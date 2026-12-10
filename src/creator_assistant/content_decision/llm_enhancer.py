"""LLM enhancement layer: upgrade template copy to generated copy via the configured LLM.

The deterministic planner (``planner.py``) produces a working plan with
template-derived ``positioning_summary``, per-topic ``opening_hook``/
``title_options``/``cover_direction``, and 30-day calendar
``suggested_title``s. This module is an optional post-build pass that asks the
LLM to rewrite those copy fields into sharper, more specific narrative,
grounded in the brief + the top benchmark evidence.

Design constraints (from the plan's acceptance criteria):
- LLM failure must NOT block the deterministic pipeline or report generation —
  every call is wrapped and falls back to the template copy on ``LLMError`` or
  malformed output. The pipeline remains correct without an API key.
- ``chat_fn`` is injected (default ``chat_json``) so tests mock the LLM without
  network, matching the ``title_paradigm.py`` pattern.
- Only copy fields are touched — scores, evidence ids, topic ids, calendar
  objectives/structure are untouched (they are the deterministic truth the LLM
  must not override).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from typing import Any

from creator_assistant.content_decision.schemas import (
    ContentCalendarDraft,
    ContentDecisionResult,
    ExecutionBriefDraft,
    NewAccountBrief,
)
from creator_assistant.llm.client import LLMError, chat_json

# Three LLM call shapes per enhance: one account-level positioning narrative,
# one per-topic execution-copy call (hook + titles + cover direction), and one
# batched call for all 30 calendar day-titles. Keeping them separate (rather
# than one giant call) means a failure on the cheap positioning/calendar call
# can't nuke the more valuable per-topic briefs, and the per-topic call stays
# scoped to the topics that actually have evidence.

_SYSTEM_PROMPT = (
    "你是抖音/小红书/YouTube 新账号内容策划师。根据给定的账号简报和对标证据，"
    "把模板化的定位总结和标题打磨成更具体、更有差异化的可执行文案。"
    "严格只返回 JSON，不要任何解释文字或 markdown 代码块。"
)

_MAX_EVIDENCE_SUMMARY = 8  # cap items fed to the LLM to bound prompt size


def enhance_content_decision(
    result: ContentDecisionResult,
    *,
    chat_fn: Callable[..., Any] = chat_json,
) -> ContentDecisionResult:
    """Return a new result with LLM-polished positioning + execution + calendar copy.

    Pure of side effects beyond the ``chat_fn`` call. On any LLM failure the
    corresponding field keeps its template value (the function never raises on
    LLM problems — it degrades gracefully). Returns a new frozen dataclass;
    ``result`` is not mutated.

    Three LLM call shapes: one account-level positioning call, one per-topic
    execution-copy call (hook + titles + cover direction), and one batched
    call covering all 30 calendar day-titles. Each is independent — a failure
    on the cheap positioning/calendar call can't nuke the per-topic briefs,
    and vice versa.
    """
    brief = result.brief
    evidence_summary = _summarize_evidence(result)

    positioning = _enhance_positioning(brief, evidence_summary, chat_fn)

    execution_briefs = [_enhance_execution_brief(brief, brief_item, chat_fn) for brief_item in result.execution_briefs]

    calendar = _enhance_calendar(brief, result.calendar, chat_fn)

    return replace(
        result,
        positioning_summary=positioning,
        execution_briefs=execution_briefs,
        calendar=calendar,
    )


def _enhance_positioning(
    brief: NewAccountBrief,
    evidence_summary: list[dict[str, Any]],
    chat_fn: Callable[..., Any],
) -> str:
    """Ask the LLM for a sharper positioning narrative; fall back to the template."""
    template = (
        f"{brief.account_name} 应先围绕「{brief.vertical}」服务「{brief.target_audience}」，"
        f"用 {brief.production_capacity} 验证可重复选题。"
    )
    user_msg = (
        f"账号名：{brief.account_name}\n"
        f"赛道：{brief.vertical}\n"
        f"目标受众：{brief.target_audience}\n"
        f"内容目标：{brief.content_goal}\n"
        f"人设：{brief.persona}\n"
        f"产能：{brief.production_capacity}\n"
        f"对标高赞选题样本（最多{_MAX_EVIDENCE_SUMMARY}条）：{evidence_summary}\n\n"
        "请基于以上信息，为这个新账号写一段 2-3 句的定位总结：要具体点出"
        "切入角度、与对标的差异、以及早期 30 天验证什么。严格返回如下 JSON：\n"
        '{"positioning_summary": "…"}'
    )
    try:
        payload = chat_fn(
            [
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": user_msg},
            ],
            max_tokens=800,
        )
    except LLMError:
        return template

    text = _extract_field(payload, "positioning_summary")
    return text.strip() if text else template


def _enhance_execution_brief(
    brief: NewAccountBrief,
    brief_item: ExecutionBriefDraft,
    chat_fn: Callable[..., Any],
) -> ExecutionBriefDraft:
    """Polish one execution brief's hook + title options; fall back to originals."""
    user_msg = (
        f"账号赛道：{brief.vertical}，受众：{brief.target_audience}\n"
        f"人设：{brief.persona}\n"
        f"选题：{brief_item.topic_id}\n"
        f"内容结构：{' / '.join(brief_item.structure)}\n"
        f"封面方向：{brief_item.cover_direction}\n"
        f"避免照抄：{brief_item.avoid_copying}\n"
        f"原模板开头钩子：{brief_item.opening_hook}\n"
        f"原模板标题备选：{brief_item.title_options}\n\n"
        "请把开头钩子、3 个标题备选和封面方向打磨得更具体、更有钩子感、与对标有差异。"
        "封面方向要明确大字关键词是什么、冲突句是什么、画面主体是什么，"
        "避免只写风格名词。严格返回如下 JSON（title_options 必须是 3 个字符串的数组）：\n"
        '{"opening_hook": "…", "title_options": ["…","…","…"], "cover_direction": "…"}'
    )
    try:
        payload = chat_fn(
            [
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": user_msg},
            ],
            max_tokens=1000,
        )
    except LLMError:
        return brief_item

    hook = _extract_field(payload, "opening_hook")
    titles = _extract_field(payload, "title_options")
    if not isinstance(titles, list) or not titles:
        titles = None
    else:
        titles = [str(t).strip() for t in titles if str(t).strip()]
        if len(titles) < 2:  # LLM gave too few — keep the template set
            titles = None

    cover = _extract_field(payload, "cover_direction")

    if not hook and titles is None and not cover:
        return brief_item  # nothing usable came back

    return replace(
        brief_item,
        opening_hook=(hook.strip() if hook else brief_item.opening_hook),
        title_options=titles or brief_item.title_options,
        cover_direction=(cover.strip() if cover else brief_item.cover_direction),
    )


def _summarize_evidence(result: ContentDecisionResult) -> list[dict[str, Any]]:
    """Compact the top opportunities' evidence into an LLM-friendly summary."""
    summary: list[dict[str, Any]] = []
    for opp in result.opportunities[:_MAX_EVIDENCE_SUMMARY]:
        summary.append(
            {
                "topic": opp.topic_name,
                "score": round(opp.score, 1),
                "pillar": opp.pillar,
            }
        )
    return summary


def _enhance_calendar(
    brief: NewAccountBrief,
    calendar: list[ContentCalendarDraft],
    chat_fn: Callable[..., Any],
) -> list[ContentCalendarDraft]:
    """Polish all 30-day suggested titles in one batched LLM call.

    One call covers the whole calendar (cheaper + more coherent than 30 separate
    calls). Falls back to the template titles on any LLM failure or a response
    whose title list doesn't line up 1:1 with the calendar (defensive against a
    short/long list that would misalign Day N with its topic).
    """
    if not calendar:
        return calendar

    template_titles = [item.suggested_title for item in calendar]
    topic_names = [
        item.suggested_title.split("：", 1)[0] if "：" in item.suggested_title else item.topic_id for item in calendar
    ]
    objectives = [item.objective for item in calendar]
    user_msg = (
        f"账号赛道：{brief.vertical}，受众：{brief.target_audience}\n"
        f"人设：{brief.persona}\n"
        f"产能：{brief.production_capacity}\n"
        "以下是新账号前 30 天的发布日历，每行是「第N天 | 选题 | 当天目标 | 原模板标题」：\n"
        + "\n".join(
            f"第{day}天 | {name} | {obj} | {title}"
            for day, name, obj, title in zip(
                range(1, len(calendar) + 1), topic_names, objectives, template_titles, strict=True
            )
        )
        + "\n\n请为这 30 天各打磨一个更有钩子感、更具体、且与对标有差异的标题，"
        "要贴合当天的选题和目标（test/amplify/differentiate/stabilize）。"
        "严格返回如下 JSON：\n"
        '{"titles": ["第1天标题", "第2天标题", …共30个]}'
    )
    try:
        payload = chat_fn(
            [
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": user_msg},
            ],
            max_tokens=2000,
        )
    except LLMError:
        return calendar

    titles = _extract_field(payload, "titles")
    # Defensive: must line up 1:1 with the calendar, else keep the template titles
    # (a short list would shift every subsequent day onto the wrong topic).
    if not isinstance(titles, list) or len(titles) != len(calendar):
        return calendar

    polished: list[str] = []
    for entry in titles:
        text = str(entry).strip() if entry is not None else ""
        polished.append(text)
    if any(not text for text in polished):
        return calendar  # an empty title would lose information — keep templates

    return [replace(item, suggested_title=polished[i]) for i, item in enumerate(calendar)]


def _extract_field(payload: Any, key: str) -> Any:
    """Pull a field from an LLM JSON payload, tolerating non-dict responses."""
    if not isinstance(payload, dict):
        return None
    value = payload.get(key)
    if isinstance(value, str) and not value.strip():
        return None
    return value
