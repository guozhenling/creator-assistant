from collections.abc import Generator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from creator_assistant.db.base import Base
from creator_assistant.db.models import ContentItem, JobRun, SignalEvent
from creator_assistant.db.repositories import (
    create_job_run,
    create_signal_event,
    finish_job_run,
    list_content_items,
    list_creators,
    list_job_runs,
    list_signal_events,
    upsert_content_item,
    upsert_creator,
)
from creator_assistant.normalization import NormalizedContentItem, NormalizedCreator


@pytest.fixture
def session() -> Generator[Session, None, None]:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine)
    db_session = session_factory()
    try:
        yield db_session
    finally:
        db_session.close()


def test_upsert_creator_returns_platform_and_creator_id(session: Session) -> None:
    creator = NormalizedCreator(
        platform="douyin",
        creator_id="abc",
        nickname="Alice",
        profile_url="https://x",
    )

    stored = upsert_creator(session, creator)

    assert stored.platform == "douyin"
    assert stored.creator_id == "abc"


def test_upsert_content_item_updates_existing_record(session: Session) -> None:
    first = NormalizedContentItem(
        platform="douyin",
        content_id="video-1",
        creator_id="creator-1",
        title="Old title",
        like_count=10,
    )
    second = NormalizedContentItem(
        platform="douyin",
        content_id="video-1",
        creator_id="creator-1",
        title="New title",
        like_count=99,
    )

    upsert_content_item(session, first)
    stored = upsert_content_item(session, second)

    assert stored.title == "New title"
    assert session.query(ContentItem).count() == 1


def test_job_run_lifecycle_sets_status_and_details(session: Session) -> None:
    job_run = create_job_run(
        session,
        job_name="preview:douyin",
        job_type="preview_fixture",
        details={"payload_count": 1},
    )
    finished = finish_job_run(
        session,
        job_run,
        status="completed",
        details={"creator_count": 1},
    )

    assert finished.status == "completed"
    assert finished.finished_at is not None
    assert finished.details == {"payload_count": 1, "creator_count": 1}
    assert session.query(JobRun).count() == 1


def test_create_signal_event_persists_signal_payload(session: Session) -> None:
    signal_event = create_signal_event(
        session,
        signal_type="breakout_content",
        platform="douyin",
        entity_id="video-1",
        score=2.4,
        reason={"title": "Night market skewers", "like_count": 3421},
    )

    assert signal_event.status == "open"
    assert signal_event.detected_at is not None
    assert signal_event.reason["like_count"] == 3421
    assert session.query(SignalEvent).count() == 1


def test_list_job_runs_returns_newest_first(session: Session) -> None:
    first = create_job_run(session, job_name="preview:douyin", job_type="preview_fixture")
    second = create_job_run(session, job_name="preview:xiaohongshu", job_type="preview_fixture")

    rows = list_job_runs(session, limit=10)

    assert [row.id for row in rows] == [second.id, first.id]


def test_list_signal_events_filters_by_platform(session: Session) -> None:
    create_signal_event(
        session,
        signal_type="breakout_content",
        platform="douyin",
        entity_id="video-1",
        score=2.4,
        reason={"title": "Night market skewers"},
    )
    create_signal_event(
        session,
        signal_type="creator_momentum",
        platform="xiaohongshu",
        entity_id="note-1",
        score=1.8,
        reason={"title": "Weekend cafe guide"},
    )

    rows = list_signal_events(session, platform="douyin", limit=10)

    assert len(rows) == 1
    assert rows[0].platform == "douyin"


def test_list_creators_applies_platform_and_offset(session: Session) -> None:
    upsert_creator(
        session,
        NormalizedCreator(
            platform="douyin",
            creator_id="creator-1",
            nickname="Street Food Lab",
            profile_url="https://example.com/1",
        ),
    )
    upsert_creator(
        session,
        NormalizedCreator(
            platform="douyin",
            creator_id="creator-2",
            nickname="Skewer Map",
            profile_url="https://example.com/2",
        ),
    )
    upsert_creator(
        session,
        NormalizedCreator(
            platform="xiaohongshu",
            creator_id="creator-3",
            nickname="Wander Notes",
            profile_url="https://example.com/3",
        ),
    )

    rows = list_creators(session, platform="douyin", limit=1, offset=1)

    assert len(rows) == 1
    assert rows[0].platform == "douyin"


def test_list_content_items_filters_by_creator_id(session: Session) -> None:
    upsert_content_item(
        session,
        NormalizedContentItem(
            platform="douyin",
            content_id="video-1",
            creator_id="creator-1",
            title="Night market skewers",
        ),
    )
    upsert_content_item(
        session,
        NormalizedContentItem(
            platform="douyin",
            content_id="video-2",
            creator_id="creator-2",
            title="Street sauce mix",
        ),
    )

    rows = list_content_items(session, platform="douyin", creator_id="creator-2", limit=10)

    assert len(rows) == 1
    assert rows[0].content_id == "video-2"
