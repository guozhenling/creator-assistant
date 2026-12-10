"""Load benchmark evidence (content + latest metrics + paradigm hints) from the DB.

The decision pipeline needs per-content engagement numbers and topic tags, but
``ContentItem`` stores neither metrics (those live in ``MetricSnapshot``) nor
topic tags as a column (they ride inside ``video_details``). This module joins
those back together so the planner/scorer work off rich evidence.

Metric join strategy: order by ``entity_id, snapshot_time DESC, id DESC`` and
take the first row per id (``setdefault``) — the latest snapshot wins. Paradigm
hints: same pattern keyed by ``paradigm_type``.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from creator_assistant.content_decision.schemas import BenchmarkEvidenceItem, NewAccountBrief
from creator_assistant.db.models import (
    BenchmarkGroup,
    ContentItem,
    ContentMultimodalAnalysis,
    CreatorParadigm,
    MetricSnapshot,
)


def load_benchmark_evidence(
    session: Session,
    brief: NewAccountBrief,
    limit_per_creator: int = 50,
) -> list[BenchmarkEvidenceItem]:
    """Load benchmark content items for the brief's creators with latest metrics.

    Iterates the brief's platforms × creator_ids, loads up to ``limit_per_creator``
    most recent content items per creator, and attaches the latest metric snapshot
    + the creator's latest paradigm outputs per type.
    """
    evidence: list[BenchmarkEvidenceItem] = []
    creator_ids_by_platform = _resolve_creator_ids_by_platform(session, brief)
    if not any(creator_ids_by_platform.values()):
        return evidence

    for platform in brief.platforms:
        vertical_cover = _load_latest_vertical_cover_paradigm(session, platform, brief.vertical)
        for creator_id in creator_ids_by_platform.get(platform, []):
            content_rows = (
                session.query(ContentItem)
                .filter_by(platform=platform, creator_id=creator_id)
                .order_by(ContentItem.id.desc())
                .limit(limit_per_creator)
                .all()
            )
            if not content_rows:
                continue
            paradigms = _load_latest_paradigm_hints(session, platform, creator_id)
            if vertical_cover:
                paradigms = dict(paradigms)
                paradigms["cover_vertical"] = vertical_cover
            latest_metrics = _latest_metrics_by_content_id(session, [row.content_id for row in content_rows])
            latest_multimodal = _latest_multimodal_by_content_id(session, [row.content_id for row in content_rows])
            for row in content_rows:
                metric = latest_metrics.get(row.content_id)
                details = row.video_details if isinstance(row.video_details, dict) else {}
                tags = details.get("topic_tags")
                evidence.append(
                    BenchmarkEvidenceItem(
                        platform=platform,
                        creator_id=creator_id,
                        content_id=row.content_id,
                        title=row.title or "",
                        like_count=int(getattr(metric, "like_count", None) or 0),
                        comment_count=int(getattr(metric, "comment_count", None) or 0),
                        share_count=int(getattr(metric, "share_count", None) or 0),
                        favorite_count=int(getattr(metric, "favorite_count", None) or 0),
                        view_count=getattr(metric, "view_count", None),
                        topic_tags=list(tags or []),
                        paradigm_hints=paradigms,
                        multimodal_evidence=latest_multimodal.get(row.content_id, {}),
                    )
                )
    return evidence


def _resolve_creator_ids_by_platform(
    session: Session,
    brief: NewAccountBrief,
) -> dict[str, list[str]]:
    creator_ids_by_platform: dict[str, list[str]] = {
        platform: list(brief.benchmark_creator_ids) for platform in brief.platforms
    }
    if not brief.benchmark_group_ids:
        return creator_ids_by_platform

    groups = session.query(BenchmarkGroup).filter(BenchmarkGroup.id.in_(brief.benchmark_group_ids)).all()
    for group in groups:
        if group.platform not in creator_ids_by_platform:
            continue
        existing = creator_ids_by_platform[group.platform]
        for creator_id in group.creator_ids:
            if creator_id not in existing:
                existing.append(creator_id)
    return creator_ids_by_platform


def _latest_metrics_by_content_id(session: Session, content_ids: list[str]) -> dict[str, MetricSnapshot]:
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
    latest: dict[str, MetricSnapshot] = {}
    for row in rows:
        latest.setdefault(row.entity_id, row)
    return latest


def _load_latest_paradigm_hints(session: Session, platform: str, creator_id: str) -> dict:
    rows = (
        session.query(CreatorParadigm)
        .filter_by(platform=platform, creator_id=creator_id)
        .order_by(
            CreatorParadigm.paradigm_type,
            CreatorParadigm.generated_at.desc(),
            CreatorParadigm.id.desc(),
        )
        .all()
    )
    hints: dict[str, dict] = {}
    for row in rows:
        hints.setdefault(row.paradigm_type, row.paradigm_data)
    return hints


def _load_latest_vertical_cover_paradigm(session: Session, platform: str, vertical: str) -> dict | None:
    """Load the latest vertical-level cover paradigm for the brief's vertical.

    Prefer the canonical Task 8 storage key (``vertical:{slug(vertical)}``), while
    accepting older/imported rows whose ``paradigm_data.vertical`` matches.
    """
    creator_id = f"vertical:{_slug(vertical)}"
    exact = (
        session.query(CreatorParadigm)
        .filter(
            CreatorParadigm.paradigm_type == "cover_vertical",
            CreatorParadigm.creator_id == creator_id,
            CreatorParadigm.platform == platform,
        )
        .order_by(CreatorParadigm.generated_at.desc(), CreatorParadigm.id.desc())
        .first()
    )
    if exact is not None and isinstance(exact.paradigm_data, dict):
        return exact.paradigm_data

    rows = (
        session.query(CreatorParadigm)
        .filter(
            CreatorParadigm.paradigm_type == "cover_vertical",
            CreatorParadigm.platform == platform,
        )
        .order_by(CreatorParadigm.generated_at.desc(), CreatorParadigm.id.desc())
        .all()
    )
    for row in rows:
        data = row.paradigm_data if isinstance(row.paradigm_data, dict) else {}
        if data.get("vertical") == vertical:
            return data

    rows = (
        session.query(CreatorParadigm)
        .filter(
            CreatorParadigm.paradigm_type == "cover_vertical",
            CreatorParadigm.platform == "mixed",
        )
        .order_by(CreatorParadigm.generated_at.desc(), CreatorParadigm.id.desc())
        .all()
    )
    for row in rows:
        data = row.paradigm_data if isinstance(row.paradigm_data, dict) else {}
        if data.get("vertical") == vertical and _cover_paradigm_supports_platform(row, data, platform):
            return data
    return None


def _cover_paradigm_supports_platform(
    row: CreatorParadigm,
    data: dict,
    platform: str,
) -> bool:
    if row.platform == platform:
        return True
    if row.platform != "mixed":
        return False
    return platform in set(data.get("platforms") or [])


def _slug(value: str) -> str:
    return "".join(char.lower() if char.isalnum() else "_" for char in value).strip("_") or "vertical"


def _latest_multimodal_by_content_id(session: Session, content_ids: list[str]) -> dict[str, dict]:
    """Load the most recent successful multimodal analysis per content_id.

    Only ``analysis_status == 'success'`` rows count — failed analyses never
    become fake evidence. Returns a dict keyed by content_id with the normalized
    sections + generation_assets the planner/reporter consume.
    """
    if not content_ids:
        return {}
    rows = (
        session.query(ContentMultimodalAnalysis)
        .filter(
            ContentMultimodalAnalysis.content_id.in_(content_ids),
            ContentMultimodalAnalysis.analysis_status == "success",
        )
        .order_by(
            ContentMultimodalAnalysis.content_id,
            ContentMultimodalAnalysis.created_at.desc(),
            ContentMultimodalAnalysis.id.desc(),
        )
        .all()
    )
    latest: dict[str, dict] = {}
    for row in rows:
        latest.setdefault(
            row.content_id,
            {
                "cover_style": row.cover_style_json or {},
                "video_structure": row.video_structure_json or {},
                "audio_style": row.audio_style_json or {},
                "shot_storyboard": row.shot_storyboard_json or {},
                "creative_patterns": row.creative_patterns_json or {},
                "generation_assets": row.generation_assets_json or {},
            },
        )
    return latest
