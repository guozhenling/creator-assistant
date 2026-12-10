"""Tests that content-decision evidence carries multimodal analysis (Task 4)."""

from __future__ import annotations

from pathlib import Path

from creator_assistant.content_decision.evidence import load_benchmark_evidence
from creator_assistant.content_decision.schemas import NewAccountBrief
from creator_assistant.db.models import ContentItem, Creator, MetricSnapshot
from creator_assistant.db.repositories import create_content_multimodal_analysis
from creator_assistant.db.session import session_scope
from creator_assistant.multimodal.schemas import GenerationAssets, MultimodalAnalysisResult


def test_content_decision_evidence_includes_multimodal_analysis(tmp_path: Path) -> None:
    db_url = f"sqlite+pysqlite:///{tmp_path / 'decision.db'}"
    with session_scope(db_url) as session:
        session.add(
            Creator(
                platform="xiaohongshu",
                creator_id="creator-1",
                nickname="对标账号",
                profile_url="https://example.com/u/creator-1",
            )
        )
        session.add(
            ContentItem(
                platform="xiaohongshu",
                content_id="note-1",
                creator_id="creator-1",
                title="强开头案例",
                video_details={"topic_tags": ["职场"]},
            )
        )
        session.add(
            MetricSnapshot(
                entity_type="content",
                entity_id="note-1",
                snapshot_time=__import__("datetime").datetime(2026, 7, 13, tzinfo=__import__("datetime").timezone.utc),
                like_count=100,
            )
        )
        create_content_multimodal_analysis(
            session,
            platform="xiaohongshu",
            creator_id="creator-1",
            content_id="note-1",
            model_provider="mimo",
            model_name="mimo-v2.5",
            input_modalities=["image", "video"],
            analysis_status="success",
            result=MultimodalAnalysisResult(
                cover_style={"composition": "大字封面"},
                video_structure={"opening_3s": "先给结论"},
                creative_patterns={"replicable_template": "结论 -> 案例 -> 方法"},
                generation_assets=GenerationAssets(
                    shot_storyboard=[
                        {
                            "shot_no": 1,
                            "time_range": "0-3s",
                            "visual_prompt": "Vertical talking-head shot with bold Chinese hook text",
                            "camera_prompt": "Static camera with subtle push-in",
                            "action_prompt": "Presenter states the pain point directly",
                            "subtitle": "为什么你越努力越焦虑？",
                            "purpose": "Hook and retention",
                        }
                    ],
                    character_prompt="A sincere workplace-growth presenter, clean urban style, not based on a real person.",
                    bgm_prompt="Light lofi pop beat, 95-110 BPM, optimistic but restrained.",
                    voice_prompt="Warm Mandarin narration, medium-fast pace, explanatory and empathetic.",
                    cover_prompt="Minimal vertical cover with large Chinese question text and warm beige background.",
                    video_generation_prompt="Create a 45-second vertical workplace-growth short video with a pain-point hook.",
                    negative_prompt="No copied face, voice, watermark, logo, exact room, exact outfit, or exact copyrighted shot sequence.",
                    adaptation_notes=["Keep the structure, replace examples with the new account's niche."],
                ),
            ),
        )
        brief = NewAccountBrief(
            account_name="新号",
            vertical="职场成长",
            target_audience="职场新人",
            platforms=["xiaohongshu"],
            benchmark_creator_ids=["creator-1"],
            content_goal="30天验证3个选题",
            persona="理性",
            production_capacity="每天1条",
        )
        evidence = load_benchmark_evidence(session, brief)

    assert evidence[0].multimodal_evidence["cover_style"]["composition"] == "大字封面"
    assert evidence[0].multimodal_evidence["video_structure"]["opening_3s"] == "先给结论"
    assert evidence[0].multimodal_evidence["generation_assets"]["bgm_prompt"].startswith("Light lofi")


def test_content_decision_evidence_without_multimodal_is_empty(tmp_path: Path) -> None:
    """When no multimodal analysis exists, evidence still loads with empty multimodal_evidence."""
    db_url = f"sqlite+pysqlite:///{tmp_path / 'decision-nomulti.db'}"
    with session_scope(db_url) as session:
        session.add(
            Creator(
                platform="xiaohongshu",
                creator_id="creator-1",
                nickname="对标账号",
                profile_url="https://example.com/u/creator-1",
            )
        )
        session.add(
            ContentItem(
                platform="xiaohongshu",
                content_id="note-1",
                creator_id="creator-1",
                title="普通案例",
                video_details={"topic_tags": ["职场"]},
            )
        )
        brief = NewAccountBrief(
            account_name="新号",
            vertical="职场成长",
            target_audience="职场新人",
            platforms=["xiaohongshu"],
            benchmark_creator_ids=["creator-1"],
            content_goal="30天验证3个选题",
            persona="理性",
            production_capacity="每天1条",
        )
        evidence = load_benchmark_evidence(session, brief)

    assert evidence[0].multimodal_evidence == {}
