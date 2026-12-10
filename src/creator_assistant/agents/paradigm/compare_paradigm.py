"""同类型作者对比范式（cross-creator stats, no LLM）.

Groups creators by shared topic tags and compares engagement / posting cadence /
title-length / hook-distribution / cover-style across the group. Builds a
"vs peers" table per creator plus a group summary — the comparison layer that
turns single-creator paradigms into actionable benchmarking for new users.

Depends on the per-creator outputs of hook_paradigm and cover_paradigm being
available (passed in), but does not call them itself.
"""

from __future__ import annotations

import statistics
from typing import Any


def _median(xs: list[float]) -> float | None:
    return statistics.median(xs) if xs else None


def _mean(xs: list[float]) -> float | None:
    return sum(xs) / len(xs) if xs else None


def creator_engagement_profile(creator: dict, items: list[dict]) -> dict:
    """Per-creator aggregate engagement stats used in comparison."""
    likes = [it.get("like_count") for it in items if it.get("like_count") is not None]
    comments = [it.get("comment_count") for it in items if it.get("comment_count") is not None]
    shares = [it.get("share_count") for it in items if it.get("share_count") is not None]
    n = len(items)
    return {
        "creator_id": creator.get("creator_id") or creator.get("external_id"),
        "nickname": creator.get("display_name") or creator.get("nickname"),
        "platform": creator.get("platform"),
        "followers": creator.get("followers") or creator.get("follower_count"),
        "content_count": n,
        "like_median": _median([float(x) for x in likes]),
        "like_mean": _mean([float(x) for x in likes]),
        "like_max": max(likes) if likes else None,
        "comment_median": _median([float(x) for x in comments]),
        "share_median": _median([float(x) for x in shares]),
        "title_len_median": _median([len(it.get("title") or "") for it in items]) if items else None,
    }


def breakout_rate(items: list[dict], baseline: float = 1000.0) -> float:
    """Share of items whose like_count >= baseline (configurable later)."""
    if not items:
        return 0.0
    hits = sum(1 for it in items if (it.get("like_count") or 0) >= baseline)
    return round(hits / len(items), 3)


def posting_cadence(items: list[dict]) -> dict | None:
    """Median gap between consecutive posts (days), from create_time ISO strings."""
    from datetime import datetime

    times: list[datetime] = []
    for it in items:
        ct = it.get("create_time")
        if not ct:
            continue
        try:
            times.append(datetime.fromisoformat(str(ct).replace("Z", "+00:00")))
        except ValueError:
            continue
    if len(times) < 2:
        return None
    times.sort()
    gaps_days = [(times[i] - times[i - 1]).total_seconds() / 86400.0 for i in range(1, len(times))]
    return {
        "median_gap_days": round(_median(gaps_days), 2),
        "mean_gap_days": round(_mean(gaps_days), 2),
        "sampled_pairs": len(gaps_days),
    }


def topic_groups(creators_with_items: list[dict]) -> dict[str, list[str]]:
    """Map topic_tag -> list of creator_ids who use it. Used to find peer groups."""
    groups: dict[str, list[str]] = {}
    for entry in creators_with_items:
        cid = entry["creator"].get("creator_id") or entry["creator"].get("external_id")
        seen_topics: set[str] = set()
        for it in entry.get("items", []):
            for t in it.get("topic_tags") or []:
                if t:
                    seen_topics.add(t)
        for t in seen_topics:
            groups.setdefault(t, []).append(cid)
    return {t: sorted(set(ids)) for t, ids in groups.items() if len(set(ids)) >= 1}


def analyze_compare_paradigm(
    creators_with_items: list[dict],
    *,
    per_creator_paradigms: dict[str, dict] | None = None,
) -> dict[str, Any]:
    """Build the cross-creator comparison layer.

    ``creators_with_items``: list of ``{"creator": {...}, "items": [...]}``.
    ``per_creator_paradigms``: optional ``{creator_id: {"hook": {...}, "cover": {...}}}``
    so hook/cover distributions can be surfaced in the comparison.
    """
    per_creator_paradigms = per_creator_paradigms or {}

    profiles = [creator_engagement_profile(entry["creator"], entry.get("items", [])) for entry in creators_with_items]
    for prof, entry in zip(profiles, creators_with_items, strict=True):
        prof["breakout_rate"] = breakout_rate(entry.get("items", []))
        prof["cadence"] = posting_cadence(entry.get("items", []))
        cid = prof["creator_id"]
        if cid in per_creator_paradigms:
            p = per_creator_paradigms[cid]
            if hook := p.get("hook"):
                prof["dominant_hook"] = hook.get("dominant_type")
                prof["hook_distribution"] = hook.get("distribution")
            if cover := p.get("cover"):
                prof["cover_color_top"] = (cover.get("color") or {}).get("top")
                prof["cover_aspect_mean"] = (cover.get("aspect_ratio") or {}).get("mean")

    groups = topic_groups(creators_with_items)
    # Only keep groups with >=2 creators (real peer comparisons)
    peer_groups = {t: ids for t, ids in groups.items() if len(ids) >= 2}

    # Group-level medians (the "baseline" a creator is measured against)
    group_stats: dict[str, dict] = {}
    for tag, ids in peer_groups.items():
        members = [p for p in profiles if p["creator_id"] in ids]
        if not members:
            continue
        group_stats[tag] = {
            "members": ids,
            "member_count": len(members),
            "like_median_of_medians": _median([m["like_median"] for m in members if m["like_median"] is not None]),
            "breakout_rate_mean": _mean([m["breakout_rate"] for m in members]),
        }

    return {
        "note": "同类型作者对比（v1，按 topic_tags 分组；LLM 不参与，纯统计）",
        "creator_count": len(profiles),
        "profiles": profiles,
        "peer_groups": peer_groups,
        "group_stats": group_stats,
    }
