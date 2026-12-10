"""Tests for the multimodal analysis job (Task 3).

Uses a fake multimodal client so no real model API is called. Asserts that
successful analyses persist, failures persist as failed (never fake success),
and skip_existing re-runs skip already-analyzed content.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from creator_assistant.db.models import ContentItem, Creator, MetricSnapshot
from creator_assistant.db.session import session_scope
from creator_assistant.jobs.multimodal_analysis import run_multimodal_analysis
from creator_assistant.multimodal.client import MultimodalError
from creator_assistant.multimodal.schemas import GenerationAssets, MultimodalAnalysisResult


class FakeMultimodalClient:
    """Returns a normalized result with a generation-assets package."""

    def analyze_content(self, inputs):  # type: ignore[no-untyped-def]
        return MultimodalAnalysisResult(
            cover_style={"composition": "大字封面"},
            video_structure={"opening_3s": "先抛痛点"},
            audio_style={"tempo": "fast"},
            shot_storyboard={"summary": "痛点开场的口播短视频"},
            creative_patterns={"replicable_template": "痛点 -> 方法 -> 总结"},
            generation_assets=GenerationAssets(
                shot_storyboard=[
                    {
                        "shot_no": 1,
                        "time_range": "0-3s",
                        "visual_prompt": "Vertical talking-head shot with a bold Chinese pain-point hook",
                        "camera_prompt": "Static camera with subtle push-in",
                        "action_prompt": "Presenter states the problem directly",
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
            raw_model_response={"content_id": inputs.content_id},
        )


class FailingMultimodalClient:
    def analyze_content(self, inputs):  # type: ignore[no-untyped-def]
        raise MultimodalError("simulated provider failure")


def _seed_content(session) -> None:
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
            title="一个很强的开头",
            video_details={
                "cover_url": "https://example.com/cover.jpg",
                "video_url": "https://example.com/video.mp4",
            },
        )
    )
    session.add(
        MetricSnapshot(
            entity_type="content",
            entity_id="note-1",
            snapshot_time=datetime(2026, 7, 13, tzinfo=UTC),
            like_count=100,
        )
    )


def test_run_multimodal_analysis_persists_success(monkeypatch, tmp_path: Path) -> None:
    db_url = f"sqlite+pysqlite:///{tmp_path / 'multi.db'}"
    events: list[tuple] = []
    with session_scope(db_url) as session:
        _seed_content(session)

    with session_scope(db_url) as session:
        summary = run_multimodal_analysis(
            session,
            platform="xiaohongshu",
            creator_id="creator-1",
            limit=10,
            strategy="standard",
            modalities=["image", "video", "audio"],
            skip_existing=True,
            generate_assets=True,
            client=FakeMultimodalClient(),
            progress=lambda stage, level, message, details=None, **data: events.append((stage, message, data)),
        )

    assert summary["created"] == 1
    assert summary["failed"] == 0
    assert any(stage == "calling_model" for stage, _, _ in events)


def test_run_multimodal_analysis_skips_existing(monkeypatch, tmp_path: Path) -> None:
    db_url = f"sqlite+pysqlite:///{tmp_path / 'multi.db'}"
    with session_scope(db_url) as session:
        _seed_content(session)
        run_multimodal_analysis(
            session,
            platform="xiaohongshu",
            creator_id="creator-1",
            limit=10,
            strategy="standard",
            modalities=["image"],
            skip_existing=True,
            generate_assets=True,
            client=FakeMultimodalClient(),
        )
        summary = run_multimodal_analysis(
            session,
            platform="xiaohongshu",
            creator_id="creator-1",
            limit=10,
            strategy="standard",
            modalities=["image"],
            skip_existing=True,
            generate_assets=True,
            client=FakeMultimodalClient(),
        )

    assert summary["skipped"] == 1
    assert summary["created"] == 0


def test_run_multimodal_analysis_persists_failure(monkeypatch, tmp_path: Path) -> None:
    db_url = f"sqlite+pysqlite:///{tmp_path / 'multi-fail.db'}"
    with session_scope(db_url) as session:
        _seed_content(session)
        summary = run_multimodal_analysis(
            session,
            platform="xiaohongshu",
            creator_id="creator-1",
            limit=10,
            strategy="standard",
            modalities=["image"],
            skip_existing=True,
            generate_assets=True,
            client=FailingMultimodalClient(),
        )

    assert summary["failed"] == 1
    assert summary["created"] == 0
