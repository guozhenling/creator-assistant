from dataclasses import asdict
from datetime import UTC, datetime
import uuid

from creator_assistant.db.models import (
    ContentCalendarItem,
    ContentDecisionRun,
    ContentItem,
    ContentItemCoverFeature,
    ContentMultimodalAnalysis,
    Creator,
    CreatorParadigm,
    JobRun,
    LocalVideoAnalysisRun,
    MetricSnapshot,
    ModelSetting,
    SignalEvent,
    TopicExecutionBrief,
    TopicOpportunity,
)
from creator_assistant.multimodal.schemas import MultimodalAnalysisResult
from creator_assistant.normalization import NormalizedContentItem, NormalizedCreator


def upsert_creator(session, creator: NormalizedCreator) -> Creator:
    existing = (
        session.query(Creator)
        .filter_by(
            platform=creator.platform,
            creator_id=creator.creator_id,
        )
        .one_or_none()
    )

    if existing is None:
        existing = Creator(
            platform=creator.platform,
            creator_id=creator.creator_id,
            nickname=creator.nickname,
            profile_url=creator.profile_url,
            bio=creator.bio,
        )
        session.add(existing)
    else:
        existing.nickname = creator.nickname
        existing.profile_url = creator.profile_url
        existing.bio = creator.bio

    session.flush()
    return existing


def upsert_content_item(session, item: NormalizedContentItem) -> ContentItem:
    existing = (
        session.query(ContentItem)
        .filter_by(
            platform=item.platform,
            content_id=item.content_id,
        )
        .one_or_none()
    )

    if existing is None:
        existing = ContentItem(
            platform=item.platform,
            content_id=item.content_id,
            creator_id=item.creator_id,
            title=item.title,
            video_details=item.video_details,
        )
        session.add(existing)
    else:
        existing.creator_id = item.creator_id
        existing.title = item.title
        existing.video_details = item.video_details

    session.flush()
    return existing


def create_metric_snapshot(
    session,
    *,
    entity_type: str,
    entity_id: str,
    snapshot_time: datetime,
    view_count: int | None = None,
    like_count: int | None = None,
    comment_count: int | None = None,
    share_count: int | None = None,
    favorite_count: int | None = None,
    follower_count: int | None = None,
) -> MetricSnapshot:
    """Persist one metric snapshot row. Each import writes a fresh row (time-series,
    not upserted) so trend analysis can compare snapshots across imports."""
    snapshot = MetricSnapshot(
        entity_type=entity_type,
        entity_id=entity_id,
        snapshot_time=snapshot_time,
        view_count=view_count,
        like_count=like_count,
        comment_count=comment_count,
        share_count=share_count,
        favorite_count=favorite_count,
        follower_count=follower_count,
    )
    session.add(snapshot)
    session.flush()
    return snapshot


def create_job_run(session, job_name: str, job_type: str, details: dict | None = None) -> JobRun:
    job_run = JobRun(
        job_name=job_name,
        job_type=job_type,
        status="running",
        started_at=datetime.now(UTC),
        details=details,
    )
    session.add(job_run)
    session.flush()
    return job_run


def finish_job_run(
    session,
    job_run: JobRun,
    status: str,
    details: dict | None = None,
) -> JobRun:
    merged_details = dict(job_run.details or {})
    if details:
        merged_details.update(details)

    job_run.status = status
    job_run.finished_at = datetime.now(UTC)
    job_run.details = merged_details or None
    session.flush()
    return job_run


def create_signal_event(
    session,
    signal_type: str,
    platform: str,
    entity_id: str,
    score: float,
    reason: dict,
    status: str = "open",
) -> SignalEvent:
    signal_event = SignalEvent(
        signal_type=signal_type,
        platform=platform,
        entity_id=entity_id,
        score=score,
        reason=reason,
        detected_at=datetime.now(UTC),
        status=status,
    )
    session.add(signal_event)
    session.flush()
    return signal_event


def list_job_runs(session, limit: int = 20, offset: int = 0) -> list[JobRun]:
    return session.query(JobRun).order_by(JobRun.started_at.desc(), JobRun.id.desc()).offset(offset).limit(limit).all()


def list_signal_events(
    session,
    platform: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> list[SignalEvent]:
    query = session.query(SignalEvent)
    if platform is not None:
        query = query.filter_by(platform=platform)

    return query.order_by(SignalEvent.detected_at.desc(), SignalEvent.id.desc()).offset(offset).limit(limit).all()


def list_creators(
    session,
    platform: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> list[Creator]:
    query = session.query(Creator)
    if platform is not None:
        query = query.filter_by(platform=platform)

    return query.order_by(Creator.id.desc()).offset(offset).limit(limit).all()


def list_content_items(
    session,
    platform: str | None = None,
    creator_id: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> list[ContentItem]:
    query = session.query(ContentItem)
    if platform is not None:
        query = query.filter_by(platform=platform)
    if creator_id is not None:
        query = query.filter_by(creator_id=creator_id)

    return query.order_by(ContentItem.id.desc()).offset(offset).limit(limit).all()


def get_creator(session, platform: str, creator_id: str) -> Creator | None:
    """Fetch one creator by the composite key (platform, creator_id)."""
    return session.query(Creator).filter_by(platform=platform, creator_id=creator_id).one_or_none()


def get_content_item(session, platform: str, content_id: str) -> ContentItem | None:
    """Fetch one content item by the composite key (platform, content_id)."""
    return session.query(ContentItem).filter_by(platform=platform, content_id=content_id).one_or_none()


def list_metric_snapshots(
    session,
    entity_id: str,
    entity_type: str = "content",
    limit: int = 100,
) -> list[MetricSnapshot]:
    """Load a metric-snapshot time series for one entity (content or creator).

    Ordered ascending by time so the trend chart plots left→right chronologically.
    Each import writes a fresh snapshot row (time-series semantics, not upserted).
    """
    return (
        session.query(MetricSnapshot)
        .filter_by(entity_type=entity_type, entity_id=entity_id)
        .order_by(MetricSnapshot.snapshot_time.asc(), MetricSnapshot.id.asc())
        .limit(limit)
        .all()
    )


def load_paradigm_items(
    session,
    *,
    platform: str,
    creator_id: str,
    limit: int = 500,
) -> list[dict]:
    """Load a creator's content items shaped for the paradigm orchestrator.

    ``ContentItem`` does not store engagement metrics (they live in
    ``MetricSnapshot``); this joins the *latest* content-metric snapshot per item so
    the title paradigm (which ranks by like_count) has real numbers to work with.
    Returns dicts with content_id / title / like_count / cover_url / video_details /
    comment_count / share_count / create_time for the compare paradigm too.
    """
    rows = list_content_items(session, platform=platform, creator_id=creator_id, limit=limit)

    if not rows:
        return []

    content_ids = [r.content_id for r in rows]

    # Latest snapshot per content_id: rank by snapshot_time desc, keep rank 1.
    latest = (
        session.query(
            MetricSnapshot.entity_id.label("content_id"),
            MetricSnapshot.like_count,
            MetricSnapshot.comment_count,
            MetricSnapshot.share_count,
            MetricSnapshot.view_count,
            MetricSnapshot.favorite_count,
            MetricSnapshot.snapshot_time,
        )
        .filter(
            MetricSnapshot.entity_type == "content",
            MetricSnapshot.entity_id.in_(content_ids),
        )
        .order_by(MetricSnapshot.entity_id, MetricSnapshot.snapshot_time.desc())
        .all()
    )
    latest_by_id: dict[str, object] = {}
    for row in latest:
        # ordered by entity_id then time desc → first occurrence per id is the latest
        latest_by_id.setdefault(row.content_id, row)

    items: list[dict] = []
    for r in rows:
        vd = r.video_details if isinstance(r.video_details, dict) else None
        m = latest_by_id.get(r.content_id)
        items.append(
            {
                "content_id": r.content_id,
                "title": r.title or "(无标题)",
                "like_count": m.like_count if m else None,
                "comment_count": m.comment_count if m else None,
                "share_count": m.share_count if m else None,
                "view_count": m.view_count if m else None,
                "collect_count": m.favorite_count if m else None,
                "cover_url": (vd or {}).get("cover_url"),
                "video_details": vd,
                "snapshot_time": m.snapshot_time.isoformat() if m and m.snapshot_time else None,
            }
        )
    return items


def upsert_cover_feature(
    session,
    *,
    content_id: str,
    aspect_ratio: float | None = None,
    dominant_color: str | None = None,
    brightness: float | None = None,
    saturation: float | None = None,
    text_density: float | None = None,
    has_face: bool | None = None,
    face_count: int | None = None,
    ocr_text: str | None = None,
    analyzed_at: datetime | None = None,
) -> ContentItemCoverFeature:
    """Upsert one cover-feature row keyed by content_id (one feature set per content)."""
    existing = session.query(ContentItemCoverFeature).filter_by(content_id=content_id).one_or_none()
    ts = analyzed_at or datetime.now(UTC)
    if existing is None:
        existing = ContentItemCoverFeature(
            content_id=content_id,
            aspect_ratio=aspect_ratio,
            dominant_color=dominant_color,
            brightness=brightness,
            saturation=saturation,
            text_density=text_density,
            has_face=has_face,
            face_count=face_count,
            ocr_text=ocr_text,
            analyzed_at=ts,
        )
        session.add(existing)
    else:
        existing.aspect_ratio = aspect_ratio
        existing.dominant_color = dominant_color
        existing.brightness = brightness
        existing.saturation = saturation
        existing.text_density = text_density
        existing.has_face = has_face
        existing.face_count = face_count
        existing.ocr_text = ocr_text
        existing.analyzed_at = ts
    session.flush()
    return existing


def get_cover_feature(session, content_id: str) -> ContentItemCoverFeature | None:
    """Fetch the persisted cover-feature row for a content item (one per content)."""
    return session.query(ContentItemCoverFeature).filter_by(content_id=content_id).one_or_none()


# ----------------------------------------------------------------- model settings


def get_model_setting(session, model_type: str) -> ModelSetting | None:
    """Fetch one persisted model-config row by type ('text' or 'multimodal')."""
    return session.query(ModelSetting).filter_by(model_type=model_type).one_or_none()


def upsert_model_setting(
    session,
    *,
    model_type: str,
    provider: str,
    base_url: str,
    model_name: str,
    enabled: bool,
    capabilities_json: dict | None = None,
    strategy_json: dict | None = None,
    has_api_key: bool = False,
) -> ModelSetting:
    """Upsert one model-config row. Only ``has_api_key`` is stored — never the key."""
    row = get_model_setting(session, model_type)
    if row is None:
        row = ModelSetting(
            model_type=model_type,
            provider=provider,
            base_url=base_url,
            model_name=model_name,
            enabled=enabled,
            capabilities_json=capabilities_json or {},
            strategy_json=strategy_json or {},
            has_api_key=has_api_key,
        )
        session.add(row)
        session.flush()
        return row

    row.provider = provider
    row.base_url = base_url
    row.model_name = model_name
    row.enabled = enabled
    row.capabilities_json = capabilities_json or {}
    row.strategy_json = strategy_json or {}
    row.has_api_key = has_api_key
    session.flush()
    return row


def update_model_test_status(
    session,
    *,
    model_type: str,
    status: str,
    error: str | None,
) -> ModelSetting | None:
    """Record the outcome of a model connectivity test (ok/fail + error message)."""
    row = get_model_setting(session, model_type)
    if row is None:
        return None
    row.last_tested_at = datetime.now(UTC)
    row.last_test_status = status
    row.last_test_error = error
    session.flush()
    return row


# ----------------------------------------------------------------- multimodal analyses


def get_content_multimodal_analysis(
    session,
    *,
    platform: str,
    content_id: str,
) -> ContentMultimodalAnalysis | None:
    """Fetch the most-recent multimodal analysis row for a content item."""
    return (
        session.query(ContentMultimodalAnalysis)
        .filter_by(platform=platform, content_id=content_id)
        .order_by(ContentMultimodalAnalysis.created_at.desc(), ContentMultimodalAnalysis.id.desc())
        .first()
    )


def list_content_multimodal_analyses(
    session,
    *,
    platform: str | None = None,
    creator_id: str | None = None,
    limit: int = 100,
) -> list[ContentMultimodalAnalysis]:
    """List recent multimodal analyses, optionally filtered by platform/creator."""
    query = session.query(ContentMultimodalAnalysis)
    if platform:
        query = query.filter_by(platform=platform)
    if creator_id:
        query = query.filter_by(creator_id=creator_id)
    return (
        query.order_by(ContentMultimodalAnalysis.created_at.desc(), ContentMultimodalAnalysis.id.desc())
        .limit(limit)
        .all()
    )


def create_content_multimodal_analysis(
    session,
    *,
    platform: str,
    creator_id: str,
    content_id: str,
    model_provider: str,
    model_name: str,
    input_modalities: list[str],
    analysis_status: str,
    result: MultimodalAnalysisResult | None = None,
    error_message: str | None = None,
) -> ContentMultimodalAnalysis:
    """Persist one multimodal analysis row (success or failed).

    Time-series: a new row per run (not upserted) so re-analysis produces fresh
    rows. Failed runs persist ``error_message`` with status='failed' — never a
    fake-success row.
    """
    result = result or MultimodalAnalysisResult()
    row = ContentMultimodalAnalysis(
        platform=platform,
        creator_id=creator_id,
        content_id=content_id,
        model_provider=model_provider,
        model_name=model_name,
        input_modalities_json=list(input_modalities),
        analysis_status=analysis_status,
        cover_style_json=result.cover_style,
        video_structure_json=result.video_structure,
        audio_style_json=result.audio_style,
        shot_storyboard_json=result.shot_storyboard,
        creative_patterns_json=result.creative_patterns,
        generation_assets_json=result.generation_assets.model_dump() if result.generation_assets else {},
        raw_model_response_json=result.raw_model_response,
        error_message=error_message,
    )
    session.add(row)
    session.flush()
    return row


def create_creator_paradigm(
    session,
    *,
    creator_id: str,
    platform: str,
    paradigm_type: str,
    paradigm_data: dict,
    generated_at: datetime | None = None,
) -> CreatorParadigm:
    """Persist one creator paradigm analysis row (time-series, not upserted)."""
    row = CreatorParadigm(
        creator_id=creator_id,
        platform=platform,
        paradigm_type=paradigm_type,
        paradigm_data=paradigm_data,
        generated_at=generated_at or datetime.now(UTC),
    )
    session.add(row)
    session.flush()
    return row


def list_creator_paradigms(
    session,
    creator_id: str | None = None,
    paradigm_type: str | None = None,
    platform: str | None = None,
    limit: int = 20,
) -> list[CreatorParadigm]:
    query = session.query(CreatorParadigm)
    if creator_id is not None:
        query = query.filter_by(creator_id=creator_id)
    if paradigm_type is not None:
        query = query.filter_by(paradigm_type=paradigm_type)
    if platform is not None:
        query = query.filter_by(platform=platform)
    return query.order_by(CreatorParadigm.generated_at.desc(), CreatorParadigm.id.desc()).limit(limit).all()


def create_content_decision_run(
    session,
    *,
    brief,
    report_path: str | None = None,
) -> ContentDecisionRun:
    """Persist one content decision run header row.

    ``brief`` is a NewAccountBrief (Pydantic); model_dump() serializes it into
    the JSON ``brief`` column for later replay.
    """
    run = ContentDecisionRun(
        run_id=uuid.uuid4().hex,
        account_name=brief.account_name,
        vertical=brief.vertical,
        platforms=list(brief.platforms),
        brief=brief.model_dump(),
        report_path=report_path,
        generated_at=datetime.now(UTC),
    )
    session.add(run)
    session.flush()
    return run


def save_content_decision_outputs(session, *, run_id: str, result) -> None:
    """Persist the opportunities / calendar / execution briefs for a run.

    ``result`` is a ContentDecisionResult; its dataclass drafts are serialized
    via asdict() into each row's JSON ``data`` column.
    """
    run = session.query(ContentDecisionRun).filter_by(run_id=run_id).one_or_none()
    if run is not None:
        brief = dict(run.brief or {})
        brief["_outputs"] = {
            **dict(brief.get("_outputs") or {}),
            "cover_recommendations": [item.model_dump(mode="json") for item in result.cover_recommendations],
            "cover_production_plans": [item.model_dump(mode="json") for item in result.cover_production_plans],
        }
        run.brief = brief
    for item in result.opportunities:
        session.add(
            TopicOpportunity(
                run_id=run_id,
                topic_id=item.topic_id,
                topic_name=item.topic_name,
                pillar=item.pillar,
                score=item.score,
                data=asdict(item),
            )
        )
    for item in result.calendar:
        session.add(
            ContentCalendarItem(
                run_id=run_id,
                day=item.day,
                topic_id=item.topic_id,
                data=asdict(item),
            )
        )
    for item in result.execution_briefs:
        session.add(
            TopicExecutionBrief(
                run_id=run_id,
                topic_id=item.topic_id,
                data=asdict(item),
            )
        )
    session.flush()


def list_content_decision_runs(
    session,
    *,
    account_name: str | None = None,
    vertical: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> list[ContentDecisionRun]:
    query = session.query(ContentDecisionRun)
    if account_name is not None:
        query = query.filter_by(account_name=account_name)
    if vertical is not None:
        query = query.filter_by(vertical=vertical)
    return (
        query.order_by(ContentDecisionRun.generated_at.desc(), ContentDecisionRun.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


def get_content_decision_run(session, run_id: str) -> ContentDecisionRun | None:
    """Fetch a single content-decision run header by run_id (the composite-key UUID)."""
    return session.query(ContentDecisionRun).filter_by(run_id=run_id).one_or_none()


def list_topic_opportunities(session, run_id: str) -> list[TopicOpportunity]:
    return (
        session.query(TopicOpportunity)
        .filter_by(run_id=run_id)
        .order_by(TopicOpportunity.score.desc(), TopicOpportunity.id.asc())
        .all()
    )


def list_content_calendar_items(session, run_id: str) -> list[ContentCalendarItem]:
    return (
        session.query(ContentCalendarItem)
        .filter_by(run_id=run_id)
        .order_by(ContentCalendarItem.day.asc(), ContentCalendarItem.id.asc())
        .all()
    )


def list_topic_execution_briefs(session, run_id: str) -> list[TopicExecutionBrief]:
    return session.query(TopicExecutionBrief).filter_by(run_id=run_id).order_by(TopicExecutionBrief.id.asc()).all()


# ----------------------------------------------------------------- local video analysis runs


def create_local_video_analysis_run(
    session,
    *,
    run_id: str,
    source_platform: str | None,
    source_title: str | None,
    source_note: str | None,
    tags: list[str],
    original_filename: str,
    mime_type: str,
    file_size_bytes: int,
    base64_size_bytes: int,
    local_video_path: str | None,
    retain_video: bool,
    model_provider: str,
    model_name: str,
    fps: float,
    media_resolution: str,
    analysis_mode: str,
) -> LocalVideoAnalysisRun:
    """Create a pending local video analysis run row (caller commits)."""
    row = LocalVideoAnalysisRun(
        run_id=run_id,
        source_platform=source_platform,
        source_title=source_title,
        source_note=source_note,
        tags_json=tags,
        original_filename=original_filename,
        mime_type=mime_type,
        file_size_bytes=file_size_bytes,
        base64_size_bytes=base64_size_bytes,
        local_video_path=local_video_path,
        retain_video=retain_video,
        model_provider=model_provider,
        model_name=model_name,
        fps=fps,
        media_resolution=media_resolution,
        analysis_mode=analysis_mode,
        analysis_status="pending",
        parse_status="pending",
    )
    session.add(row)
    session.flush()
    return row


def update_local_video_analysis_run(session, run_id: str, **values) -> LocalVideoAnalysisRun:
    """Patch a local video analysis run by run_id (caller commits)."""
    row = get_local_video_analysis_run(session, run_id)
    if row is None:
        raise ValueError(f"Local video analysis run not found: {run_id}")
    for key, value in values.items():
        setattr(row, key, value)
    session.flush()
    return row


def get_local_video_analysis_run(session, run_id: str) -> LocalVideoAnalysisRun | None:
    return session.query(LocalVideoAnalysisRun).filter_by(run_id=run_id).one_or_none()


def list_local_video_analysis_runs(
    session,
    *,
    limit: int = 20,
    offset: int = 0,
) -> list[LocalVideoAnalysisRun]:
    return (
        session.query(LocalVideoAnalysisRun)
        .order_by(LocalVideoAnalysisRun.created_at.desc(), LocalVideoAnalysisRun.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
