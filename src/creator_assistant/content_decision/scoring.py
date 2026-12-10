"""Deterministic topic opportunity scoring (no LLM).

Scores a candidate topic against its benchmark evidence on six dimensions and
applies a risk penalty for commerce/excluded terms. Pure function of its inputs
so the planner and tests can call it freely. Output is a flat dict of
sub-scores + ``total`` (0-100), which the planner stores as ``score_breakdown``.

Weighting rationale (sums to 1.0 before risk penalty):
- benchmark_performance 0.25: does the topic actually get engagement on benchmarks?
  Scaled by evidence volume — a single viral post no longer maxes this out (a lone
  outlier is weak evidence the topic is repeatable).
- trend_momentum 0.20: how often does it recur across benchmark content? Curved so
  1 item isn't a flat 25 — momentum grows sub-linearly with volume.
- new_account_fit 0.20: does the topic text match the brief's vertical/audience/goal?
- production_feasibility 0.15: can the stated production cadence sustain it?
- differentiation 0.10: less-saturated topics (fewer benchmark hits) score higher.
- repeatability 0.10: more creators covering it ⇒ a proven repeatable angle.
"""

from __future__ import annotations

from statistics import mean

from creator_assistant.content_decision.schemas import BenchmarkEvidenceItem, NewAccountBrief

_COMMERCE_BLOCKLIST = ["带货", "直播", "购物车", "成交", "GMV"]


def score_topic_opportunity(
    topic_name: str,
    evidence: list[BenchmarkEvidenceItem],
    brief: NewAccountBrief,
) -> dict[str, float]:
    performance = _clamp(_benchmark_performance(evidence))
    trend_momentum = _clamp(_trend_momentum(len(evidence)))
    new_account_fit = _clamp(_text_fit(topic_name, brief.vertical, brief.target_audience, brief.content_goal))
    production_feasibility = _clamp(
        85 if ("每天" in brief.production_capacity or "每日" in brief.production_capacity) else 70
    )
    differentiation = _clamp(75 if len(evidence) <= 3 else 55)
    repeatability = _clamp(min(len({item.creator_id for item in evidence}) * 35 + len(evidence) * 15, 100))
    risk_penalty = _risk_penalty(topic_name, brief)

    total = (
        performance * 0.25
        + trend_momentum * 0.20
        + new_account_fit * 0.20
        + production_feasibility * 0.15
        + differentiation * 0.10
        + repeatability * 0.10
        + risk_penalty
    )

    return {
        "benchmark_performance": round(performance, 2),
        "trend_momentum": round(trend_momentum, 2),
        "new_account_fit": round(new_account_fit, 2),
        "production_feasibility": round(production_feasibility, 2),
        "differentiation": round(differentiation, 2),
        "repeatability": round(repeatability, 2),
        "risk_penalty": round(risk_penalty, 2),
        "total": round(_clamp(total), 2),
    }


def _benchmark_performance(evidence: list[BenchmarkEvidenceItem]) -> float:
    """Weighted engagement per item, averaged, then scaled by evidence volume.

    A single piece of evidence — even a viral one — is weak proof a topic is
    repeatable. We average the per-item engagement score, then damp it when the
    evidence set is thin: 1 item caps at 50, 2 at 75, >=3 can reach 100. This
    stops lone outliers from monopolizing the opportunity pool.
    """
    if not evidence:
        return 0.0
    avg_engagement = mean(_engagement_score(item) for item in evidence)
    volume_factor = _volume_factor(len(evidence))
    return avg_engagement * volume_factor


def _volume_factor(n: int) -> float:
    """Damp thin evidence: 1→0.5, 2→0.75, 3+→1.0 (full confidence)."""
    if n <= 0:
        return 0.0
    if n == 1:
        return 0.5
    if n == 2:
        return 0.75
    return 1.0


def _trend_momentum(n: int) -> float:
    """Sub-linear momentum growth so 1 item isn't a flat 25.

    Reaches ~50 at 2 items, ~70 at 4, ~85 at 6, capping at 100. Recognizes that
    recurrence matters more than raw count: the 10th occurrence adds little.
    """
    if n <= 0:
        return 0.0
    # 100 * (1 - 1/n) — n=1→0, n=2→50, n=3→67, n=4→75, n=6→83, n=10→90
    return min(100.0, 100.0 * (1 - 1.0 / n))


def _engagement_score(item: BenchmarkEvidenceItem) -> float:
    """Weighted engagement normalized to 0-100.

    Comments/shares/collects are weighted higher than likes (they signal deeper
    intent). If a view_count exists, normalize per-1000-views; otherwise fall
    back to a raw cap so missing play data doesn't zero the score.
    """
    weighted = item.like_count + item.comment_count * 4 + item.share_count * 5 + item.favorite_count * 3
    if item.view_count and item.view_count > 0:
        return min(weighted / item.view_count * 1000, 100)
    return min(weighted / 2, 100)


def _text_fit(topic_name: str, vertical: str, audience: str, goal: str) -> float:
    joined = f"{vertical} {audience} {goal}"
    if topic_name in joined or any(token and token in joined for token in topic_name.split()):
        return 100
    return 70


def _risk_penalty(topic_name: str, brief: NewAccountBrief) -> float:
    blocked = list(brief.excluded_topics)
    if brief.exclude_commerce:
        blocked.extend(_COMMERCE_BLOCKLIST)
    return -35 if any(word in topic_name for word in blocked) else 0


def _clamp(value: float, low: float = 0, high: float = 100) -> float:
    return max(low, min(high, value))
