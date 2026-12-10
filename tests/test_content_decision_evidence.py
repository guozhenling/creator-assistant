"""Tests for benchmark evidence loading (Task 2).

Verifies the loader joins the *latest* MetricSnapshot per content item (not the
older one), reads topic_tags from video_details, and surfaces paradigm hints.
"""

from datetime import UTC, datetime

from creator_assistant.content_decision.evidence import load_benchmark_evidence
from creator_assistant.content_decision.schemas import NewAccountBrief
from creator_assistant.db.models import BenchmarkGroup
from creator_assistant.db.repositories import (
    create_creator_paradigm,
    create_metric_snapshot,
    upsert_content_item,
    upsert_creator,
)
from creator_assistant.normalization import NormalizedContentItem, NormalizedCreator


def _brief(creator_ids: list[str]) -> NewAccountBrief:
    return NewAccountBrief(
        account_name="AI效率观察",
        vertical="AI工具",
        target_audience="知识工作者",
        platforms=["douyin"],
        benchmark_creator_ids=creator_ids,
        content_goal="验证选题",
        persona="专业",
        production_capacity="每天1条",
    )


def test_load_benchmark_evidence_joins_latest_metrics(db_session):
    upsert_creator(
        db_session,
        NormalizedCreator("douyin", "c1", "账号1", "https://x", None),
    )
    upsert_content_item(
        db_session,
        NormalizedContentItem(
            platform="douyin",
            content_id="v1",
            creator_id="c1",
            title="普通人如何开始做AI账号",
            video_details={"topic_tags": ["AI账号", "新手"]},
        ),
    )
    # older snapshot — must be ignored in favor of the newer one
    create_metric_snapshot(
        db_session,
        entity_type="content",
        entity_id="v1",
        snapshot_time=datetime(2026, 7, 1, tzinfo=UTC),
        like_count=10,
    )
    create_metric_snapshot(
        db_session,
        entity_type="content",
        entity_id="v1",
        snapshot_time=datetime(2026, 7, 2, tzinfo=UTC),
        like_count=99,
        comment_count=8,
        share_count=7,
        favorite_count=6,
        view_count=1000,
    )

    evidence = load_benchmark_evidence(db_session, _brief(["c1"]))

    assert len(evidence) == 1
    item = evidence[0]
    assert item.content_id == "v1"
    assert item.like_count == 99  # latest, not 10
    assert item.comment_count == 8
    assert item.share_count == 7
    assert item.favorite_count == 6
    assert item.view_count == 1000
    assert item.topic_tags == ["AI账号", "新手"]


def test_load_benchmark_evidence_attaches_latest_paradigm_hints(db_session):
    upsert_creator(
        db_session,
        NormalizedCreator("douyin", "c2", "账号2", "https://x", None),
    )
    upsert_content_item(
        db_session,
        NormalizedContentItem(
            platform="douyin",
            content_id="v2",
            creator_id="c2",
            title="AI工具实战",
            video_details={"topic_tags": ["AI工具"]},
        ),
    )
    create_metric_snapshot(
        db_session,
        entity_type="content",
        entity_id="v2",
        snapshot_time=datetime(2026, 7, 2, tzinfo=UTC),
        like_count=50,
    )
    create_creator_paradigm(
        db_session,
        creator_id="c2",
        platform="douyin",
        paradigm_type="hook",
        paradigm_data={"dominant_type": "question"},
        generated_at=datetime(2026, 7, 1, tzinfo=UTC),
    )
    create_creator_paradigm(
        db_session,
        creator_id="c2",
        platform="douyin",
        paradigm_type="hook",
        paradigm_data={"dominant_type": "emotion"},  # newer — should win
        generated_at=datetime(2026, 7, 2, tzinfo=UTC),
    )

    evidence = load_benchmark_evidence(db_session, _brief(["c2"]))

    assert evidence[0].paradigm_hints["hook"]["dominant_type"] == "emotion"


def test_load_benchmark_evidence_returns_empty_when_no_creators(db_session):
    evidence = load_benchmark_evidence(db_session, _brief([]))
    assert evidence == []


def test_load_benchmark_evidence_respects_per_creator_limit(db_session):
    upsert_creator(
        db_session,
        NormalizedCreator("douyin", "c3", "账号3", "https://x", None),
    )
    for i in range(5):
        upsert_content_item(
            db_session,
            NormalizedContentItem(
                platform="douyin",
                content_id=f"v3_{i}",
                creator_id="c3",
                title=f"AI工具 第{i}条",
                video_details={"topic_tags": ["AI工具"]},
            ),
        )
        create_metric_snapshot(
            db_session,
            entity_type="content",
            entity_id=f"v3_{i}",
            snapshot_time=datetime(2026, 7, 2, tzinfo=UTC),
            like_count=10 + i,
        )

    evidence = load_benchmark_evidence(db_session, _brief(["c3"]), limit_per_creator=3)
    assert len(evidence) == 3


def test_load_benchmark_evidence_supports_benchmark_group_ids(db_session):
    upsert_creator(
        db_session,
        NormalizedCreator("douyin", "cg1", "分组账号", "https://x", None),
    )
    upsert_content_item(
        db_session,
        NormalizedContentItem(
            platform="douyin",
            content_id="vg1",
            creator_id="cg1",
            title="AI工具拆解",
            video_details={"topic_tags": ["AI工具"]},
        ),
    )
    create_metric_snapshot(
        db_session,
        entity_type="content",
        entity_id="vg1",
        snapshot_time=datetime(2026, 7, 2, tzinfo=UTC),
        like_count=66,
    )
    db_session.add(
        BenchmarkGroup(
            group_id="ai-growth",
            group_name="AI Growth",
            platform="douyin",
            vertical="AI工具",
            creator_ids=["cg1"],
            priority=1,
            owner="test",
        )
    )
    db_session.flush()
    group = db_session.query(BenchmarkGroup).filter_by(group_id="ai-growth").one()

    brief = NewAccountBrief(
        account_name="AI效率观察",
        vertical="AI工具",
        target_audience="知识工作者",
        platforms=["douyin"],
        benchmark_group_ids=[group.id],
        content_goal="验证选题",
        persona="专业",
        production_capacity="每天1条",
    )

    evidence = load_benchmark_evidence(db_session, brief)

    assert len(evidence) == 1
    assert evidence[0].creator_id == "cg1"
