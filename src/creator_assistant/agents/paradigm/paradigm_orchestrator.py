"""范式流水线 orchestrator：给定 creator → 跑 hook/cover/title 范式 → 入库。

入口 ``analyze_creator_paradigms``：从已导入的 ContentItem + 创作者原始 payload
（含 cover_url/topic_tags）跑四范式里的三个（hook/cover/title），结果写入
``creator_paradigms`` 表。compare 是跨创作者的，由 ``analyze_compare_paradigms``
单独处理。

设计：范式 agent 是纯函数（输入数据、输出 dict），持久化在这里做。LLM 调用
通过依赖注入（``chat_fn``）便于测试 mock。
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from creator_assistant.agents.paradigm.cover_paradigm import (
    aggregate_cover_paradigm,
    analyze_covers,
)
from creator_assistant.agents.paradigm.hook_paradigm import analyze_hook_paradigm
from creator_assistant.agents.paradigm.title_paradigm import analyze_title_paradigm
from creator_assistant.db.repositories import (
    create_creator_paradigm,
    list_content_items,
    upsert_cover_feature,
)


def _items_with_payload_fields(session: Session, platform: str, creator_id: str) -> list[dict]:
    """Load persisted content items for a creator and attach cover_url from the
    raw payload (cover_url isn't a normalized ContentItem column — it lives in the
    imported payload; here we approximate by reading ContentItem rows + their
    video_details if any).

    NOTE: cover_url透传需要 raw payload。当前 ContentItem 不存 cover_url，故封面范式
    的 cover 取自 video_details.cover_url（脚本导出有），或为空跳过该条。
    """
    rows = list_content_items(session, platform=platform, creator_id=creator_id, limit=500)
    items: list[dict] = []
    for r in rows:
        vd = r.video_details if isinstance(r.video_details, dict) else None
        items.append(
            {
                "content_id": r.content_id,
                "title": r.title or "",
                "cover_url": (vd or {}).get("cover_url") if vd else None,
                "video_details": vd,
            }
        )
    return items


def analyze_creator_paradigms(
    session: Session,
    *,
    platform: str,
    creator_id: str,
    nickname: str,
    items: list[dict] | None = None,
    run_cover: bool = True,
    run_title: bool = True,
    chat_fn: Any = None,
    cover_fetcher: Any = None,
) -> dict[str, Any]:
    """Run hook (+optional cover/title) paradigms for one creator and persist results.

    ``items``: optional pre-loaded item dicts (with content_id/title/cover_url/like_count).
               If None, loads from DB. For cover/title范式, items should carry like_count
               and cover_url — best supplied from the import payload before it's normalized away.
    ``chat_fn``: injected LLM JSON caller for title paradigm (tests mock this).
    ``cover_fetcher``: injected cover-image fetcher for cover paradigm (tests mock this).
                       If None, uses the module default (real network). Orchestrator re-reads
                       ``cover_paradigm._fetch_image_bytes`` at call time when not supplied,
                       so monkeypatching that module attribute works for tests.
    """
    if items is None:
        items = _items_with_payload_fields(session, platform, creator_id)

    now = datetime.now(UTC)
    results: dict[str, Any] = {"creator_id": creator_id, "platform": platform, "ran_at": now.isoformat()}

    # ① hook paradigm (rule-based, always runs — cheap)
    hook_data = analyze_hook_paradigm(items)
    create_creator_paradigm(
        session,
        creator_id=creator_id,
        platform=platform,
        paradigm_type="hook",
        paradigm_data=hook_data,
        generated_at=now,
    )
    results["hook"] = hook_data

    # ② cover paradigm (local PIL, network-bound)
    if run_cover:
        # Resolve fetcher: explicit injection wins; otherwise re-read the module-level
        # name so tests can monkeypatch cover_paradigm._fetch_image_bytes after import.
        fetcher = cover_fetcher
        if fetcher is None:
            from creator_assistant.agents.paradigm import cover_paradigm as cp

            fetcher = cp._fetch_image_bytes
        features = analyze_covers(items, fetcher=fetcher)
        for f in features:
            if f.error is None:
                upsert_cover_feature(
                    session,
                    content_id=f.content_id,
                    aspect_ratio=f.aspect_ratio,
                    dominant_color=f.dominant_color,
                    brightness=f.brightness,
                    saturation=f.saturation,
                    text_density=f.text_density,
                    has_face=f.has_face,
                    face_count=f.face_count,
                    ocr_text=f.ocr_text,
                    analyzed_at=now,
                )
        cover_data = aggregate_cover_paradigm(features)
        create_creator_paradigm(
            session,
            creator_id=creator_id,
            platform=platform,
            paradigm_type="cover",
            paradigm_data=cover_data,
            generated_at=now,
        )
        results["cover"] = cover_data
        results["cover_features_count"] = sum(1 for f in features if f.error is None)

    # ③ title paradigm (LLM) — skipped if no key / not requested / too few titles
    if run_title:
        title_data = analyze_title_paradigm(nickname, items, chat_fn=chat_fn)
        create_creator_paradigm(
            session,
            creator_id=creator_id,
            platform=platform,
            paradigm_type="title",
            paradigm_data=title_data,
            generated_at=now,
        )
        results["title"] = title_data

    return results
