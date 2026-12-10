from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from creator_assistant.db.models import ContentItem, CreatorParadigm, MetricSnapshot


@dataclass(frozen=True)
class CoverCandidate:
    platform: str
    creator_id: str
    content_id: str
    title: str
    cover_url: str
    metrics: dict


def load_cover_candidates(session: Session, *, platform: str, creator_id: str, limit: int) -> list[CoverCandidate]:
    rows = (
        session.query(ContentItem)
        .filter_by(platform=platform, creator_id=creator_id)
        .order_by(ContentItem.id.desc())
        .limit(limit)
        .all()
    )
    latest_metrics = _latest_metrics_by_content_id(session, [row.content_id for row in rows])
    peer_likes = [
        int(metric["like_count"]) for metric in latest_metrics.values() if metric.get("like_count") is not None
    ]

    candidates: list[CoverCandidate] = []
    for row in rows:
        details = row.video_details if isinstance(row.video_details, dict) else {}
        cover_url = details.get("cover_url") or details.get("cover") or details.get("thumbnail")
        if not cover_url:
            continue

        metrics = dict(latest_metrics.get(row.content_id, {}))
        metrics["performance_label"] = performance_label_for_metrics(metrics, peer_likes)
        candidates.append(
            CoverCandidate(
                platform=row.platform,
                creator_id=row.creator_id,
                content_id=row.content_id,
                title=row.title or "",
                cover_url=str(cover_url),
                metrics=metrics,
            )
        )
    return candidates


def performance_label_for_metrics(metrics: dict, peer_like_counts: list[int]) -> str:
    if metrics.get("like_count") is None:
        return "unknown"
    if not peer_like_counts:
        return "unknown"

    likes = int(metrics["like_count"])
    sorted_likes = sorted(peer_like_counts)
    low_cutoff = sorted_likes[max(0, int(len(sorted_likes) * 0.33) - 1)]
    high_cutoff = sorted_likes[min(len(sorted_likes) - 1, int(len(sorted_likes) * 0.67))]
    if likes >= high_cutoff:
        return "high"
    if likes <= low_cutoff:
        return "low"
    return "medium"


def load_latest_cover_paradigms(
    session: Session,
    *,
    paradigm_type: str,
    platform: str | None = None,
    creator_id: str | None = None,
) -> list[CreatorParadigm]:
    query = session.query(CreatorParadigm).filter_by(paradigm_type=paradigm_type)
    if platform is not None:
        query = query.filter_by(platform=platform)
    if creator_id is not None:
        query = query.filter_by(creator_id=creator_id)
    return query.order_by(CreatorParadigm.generated_at.desc(), CreatorParadigm.id.desc()).all()


def _latest_metrics_by_content_id(session: Session, content_ids: list[str]) -> dict[str, dict]:
    if not content_ids:
        return {}

    rows = (
        session.query(MetricSnapshot)
        .filter(
            MetricSnapshot.entity_type == "content",
            MetricSnapshot.entity_id.in_(content_ids),
        )
        .order_by(
            MetricSnapshot.entity_id,
            MetricSnapshot.snapshot_time.desc(),
            MetricSnapshot.id.desc(),
        )
        .all()
    )
    latest: dict[str, dict] = {}
    for row in rows:
        latest.setdefault(
            row.entity_id,
            {
                "like_count": row.like_count,
                "comment_count": row.comment_count,
                "favorite_count": row.favorite_count,
                "share_count": row.share_count,
                "view_count": row.view_count,
                "follower_count": row.follower_count,
            },
        )
    return latest
