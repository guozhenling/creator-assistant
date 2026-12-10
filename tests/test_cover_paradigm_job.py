from datetime import UTC, datetime

from creator_assistant.db.models import ContentItem, ContentMultimodalAnalysis, CreatorParadigm, MetricSnapshot
from creator_assistant.db.session import session_scope
from creator_assistant.jobs.cover_paradigm_analysis import run_cover_paradigm_analysis
from creator_assistant.multimodal.client import MultimodalError
from creator_assistant.multimodal.schemas import MultimodalAnalysisResult


class FakeCoverClient:
    def __init__(self) -> None:
        self.calls = 0

    def analyze_content(self, inputs):
        self.calls += 1
        if "fail" in (inputs.cover_url or ""):
            raise MultimodalError("cover url failed")
        return MultimodalAnalysisResult(
            cover_style={
                "cover_archetype": "人物强情绪大字封面",
                "visual_summary": "人物近景配大字标题。",
                "composition": {"subject_scale": "close_up"},
                "text_overlay": {"headline_structure": "反差悬念"},
                "emotion_hook": {"primary_emotion": "焦虑"},
                "visual_anchor": {"type": "face"},
                "color_lighting_style": {"contrast": "high"},
                "layout_rule": {"mobile_readability": "强"},
                "production_assets": {
                    "image_generation_prompt": "Original portrait with title safe area.",
                    "cover_copy_templates": ["别再X了"],
                    "font_layout_guidance": "粗黑体。",
                    "negative_prompt": (
                        "No copied face, voice, watermark, logo, exact room, exact outfit or "
                        "clothing, exact cover text, or exact composition."
                    ),
                    "adaptation_notes": ["按新账号重写。"],
                },
            },
            video_structure={},
            audio_style={},
            shot_storyboard={},
            creative_patterns={},
        )


class MediaUnavailableClient:
    def analyze_content(self, inputs):
        return MultimodalAnalysisResult(
            cover_style={"media_unavailable": True},
            creative_patterns={"media_fallback_reason": "provider received 403 for cover url"},
        )


def _seed_cover_candidates(database_url: str) -> None:
    with session_scope(database_url) as session:
        for index, cover_url in enumerate(
            ["https://example.com/a.jpg", "https://example.com/b.jpg", "https://example.com/fail.jpg"],
            start=1,
        ):
            session.add(
                ContentItem(
                    platform="douyin",
                    creator_id="creator-1",
                    content_id=f"content-{index}",
                    title=f"标题{index}",
                    video_details={"cover_url": cover_url},
                )
            )
            session.add(
                MetricSnapshot(
                    entity_type="content",
                    entity_id=f"content-{index}",
                    snapshot_time=datetime.now(UTC),
                    like_count=index * 100,
                    comment_count=index,
                    favorite_count=index,
                    share_count=index,
                )
            )


def _seed_single_cover_candidate(
    database_url: str,
    *,
    platform: str = "douyin",
    creator_id: str = "creator-1",
    content_id: str = "content-1",
    cover_url: str = "https://example.com/a.jpg",
) -> None:
    with session_scope(database_url) as session:
        session.add(
            ContentItem(
                platform=platform,
                creator_id=creator_id,
                content_id=content_id,
                title="标题1",
                video_details={"cover_url": cover_url},
            )
        )
        session.add(
            MetricSnapshot(
                entity_type="content",
                entity_id=content_id,
                snapshot_time=datetime.now(UTC),
                like_count=100,
                comment_count=1,
                favorite_count=1,
                share_count=1,
            )
        )


def _valid_persisted_cover_analysis(*, creator_id: str, content_id: str) -> dict:
    return {
        "platform": "douyin",
        "creator_id": creator_id,
        "content_id": content_id,
        "source_url": "https://example.com/old.jpg",
        "status": "success",
        "cover_archetype": "旧账号封面",
        "visual_summary": "另一个账号的旧封面分析。",
        "composition": {"subject_scale": "close_up"},
        "text_overlay": {"headline_structure": "旧标题"},
        "emotion_hook": {"primary_emotion": "焦虑"},
        "visual_anchor": {"type": "face"},
        "color_lighting_style": {"contrast": "high"},
        "layout_rule": {"mobile_readability": "强"},
        "production_assets": {
            "image_generation_prompt": "Original portrait with title safe area.",
            "cover_copy_templates": ["别再X了"],
            "font_layout_guidance": "粗黑体。",
            "negative_prompt": (
                "No copied face, voice, watermark, logo, exact room, exact outfit or "
                "clothing, exact cover text, or exact composition."
            ),
            "adaptation_notes": ["按新账号重写。"],
        },
        "performance_context": {
            "performance_label": "high",
            "caveat": "互动表现仅作相关性参考，不代表封面因果贡献",
        },
        "raw_model_response": {},
    }


def test_run_cover_paradigm_analysis_persists_results_and_skips_successes(tmp_path) -> None:
    database_url = f"sqlite+pysqlite:///{tmp_path / 'db.sqlite'}"
    _seed_cover_candidates(database_url)

    with session_scope(database_url) as session:
        summary = run_cover_paradigm_analysis(
            session,
            scope="vertical",
            platforms=["douyin"],
            creator_ids=["creator-1"],
            benchmark_group_ids=[],
            vertical="AI工具",
            items_per_creator=20,
            template_count=5,
            include_metrics=True,
            skip_existing=False,
            client=FakeCoverClient(),
        )

        assert summary["analyzed"] == 2
        assert summary["failed"] == 1
        assert summary["skipped"] == 0
        account = session.query(CreatorParadigm).filter_by(paradigm_type="cover_multimodal").one()
        vertical = session.query(CreatorParadigm).filter_by(paradigm_type="cover_vertical").one()
        failed = session.query(ContentMultimodalAnalysis).filter_by(analysis_status="failed").one()
        successful = session.query(ContentMultimodalAnalysis).filter_by(analysis_status="success").all()
        assert account.paradigm_data["scope"] == "account"
        assert vertical.creator_id == "vertical:ai工具"
        assert vertical.paradigm_data["scope"] == "vertical"
        assert failed.error_message == "cover url failed"
        assert len(successful) == 2
        assert successful[0].cover_style_json["status"] == "success"

    with session_scope(database_url) as session:
        summary = run_cover_paradigm_analysis(
            session,
            scope="account",
            platforms=["douyin"],
            creator_ids=["creator-1"],
            benchmark_group_ids=[],
            vertical=None,
            items_per_creator=20,
            template_count=5,
            include_metrics=True,
            skip_existing=True,
            client=FakeCoverClient(),
        )

        assert summary["analyzed"] == 0
        assert summary["failed"] == 1
        assert summary["skipped"] == 2
        latest_account = (
            session.query(CreatorParadigm)
            .filter_by(paradigm_type="cover_multimodal")
            .order_by(CreatorParadigm.id.desc())
            .first()
        )
        assert latest_account is not None
        assert latest_account.paradigm_data["analysis_depth"]["analyzed_items"] == 2


def test_run_cover_paradigm_analysis_rejects_empty_cover_candidates(tmp_path) -> None:
    database_url = f"sqlite+pysqlite:///{tmp_path / 'db.sqlite'}"
    _seed_single_cover_candidate(database_url, platform="douyin", creator_id="creator-1")

    with session_scope(database_url) as session:
        try:
            run_cover_paradigm_analysis(
                session,
                scope="account",
                platforms=["xiaohongshu"],
                creator_ids=["creator-1"],
                benchmark_group_ids=[],
                vertical=None,
                items_per_creator=20,
                template_count=5,
                include_metrics=True,
                skip_existing=False,
                client=FakeCoverClient(),
            )
        except ValueError as exc:
            assert "未找到封面候选" in str(exc)
            assert "xiaohongshu" in str(exc)
            assert "creator-1" in str(exc)
        else:
            raise AssertionError("expected empty cover candidates to fail")

        assert session.query(CreatorParadigm).count() == 0


def test_run_cover_paradigm_analysis_emits_cover_candidate_count(tmp_path) -> None:
    database_url = f"sqlite+pysqlite:///{tmp_path / 'db.sqlite'}"
    _seed_cover_candidates(database_url)
    events = []

    with session_scope(database_url) as session:
        run_cover_paradigm_analysis(
            session,
            scope="account",
            platforms=["douyin"],
            creator_ids=["creator-1"],
            benchmark_group_ids=[],
            vertical=None,
            items_per_creator=20,
            template_count=5,
            include_metrics=True,
            skip_existing=False,
            client=FakeCoverClient(),
            progress=lambda stage, level, message, details=None: events.append(
                {"stage": stage, "level": level, "message": message, "details": details or {}}
            ),
        )

    candidate_events = [event for event in events if event["stage"] == "loading_content"]
    assert any("找到 3 个封面候选" in event["message"] for event in candidate_events)
    assert any(event["details"].get("candidate_count") == 3 for event in candidate_events)


def test_run_cover_paradigm_analysis_treats_media_unavailable_as_failed(tmp_path) -> None:
    database_url = f"sqlite+pysqlite:///{tmp_path / 'db.sqlite'}"
    _seed_single_cover_candidate(database_url)

    with session_scope(database_url) as session:
        summary = run_cover_paradigm_analysis(
            session,
            scope="account",
            platforms=["douyin"],
            creator_ids=["creator-1"],
            benchmark_group_ids=[],
            vertical=None,
            items_per_creator=20,
            template_count=5,
            include_metrics=True,
            skip_existing=False,
            client=MediaUnavailableClient(),
        )

        assert summary["analyzed"] == 0
        assert summary["failed"] == 1
        failed = session.query(ContentMultimodalAnalysis).filter_by(analysis_status="failed").one()
        account = session.query(CreatorParadigm).filter_by(paradigm_type="cover_multimodal").one()
        assert "cover media unavailable" in (failed.error_message or "")
        assert "403" in (failed.error_message or "")
        assert account.paradigm_data["analysis_depth"]["analyzed_items"] == 0


def test_skip_existing_does_not_reuse_another_creators_content_id(tmp_path) -> None:
    database_url = f"sqlite+pysqlite:///{tmp_path / 'db.sqlite'}"
    _seed_single_cover_candidate(database_url, creator_id="creator-1", content_id="shared-content")
    client = FakeCoverClient()

    with session_scope(database_url) as session:
        session.add(
            ContentMultimodalAnalysis(
                platform="douyin",
                creator_id="creator-2",
                content_id="shared-content",
                model_provider="test",
                model_name="cover_semantics",
                input_modalities_json=["image"],
                analysis_status="success",
                cover_style_json=_valid_persisted_cover_analysis(
                    creator_id="creator-2",
                    content_id="shared-content",
                ),
            )
        )

    with session_scope(database_url) as session:
        summary = run_cover_paradigm_analysis(
            session,
            scope="account",
            platforms=["douyin"],
            creator_ids=["creator-1"],
            benchmark_group_ids=[],
            vertical=None,
            items_per_creator=20,
            template_count=5,
            include_metrics=True,
            skip_existing=True,
            client=client,
        )

        assert summary["analyzed"] == 1
        assert summary["skipped"] == 0
        assert client.calls == 1
