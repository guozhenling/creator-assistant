import json
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from creator_assistant.agents.orchestrator import Orchestrator
from creator_assistant.db.base import Base
from creator_assistant.db.models import ContentItem, Creator, JobRun, SignalEvent


def _load_fixture(name: str) -> dict:
    fixture_path = Path(__file__).parent / "fixtures" / name
    return json.loads(fixture_path.read_text())


def test_run_fixture_preview_normalizes_supported_platforms() -> None:
    orchestrator = Orchestrator()

    summary = orchestrator.run_fixture_preview(
        {
            "douyin": [_load_fixture("douyin_creator.json")],
            "xiaohongshu": [_load_fixture("xiaohongshu_creator.json")],
        }
    )

    assert summary["jobs_started"] == 2
    assert summary["warnings"] == []
    assert len(summary["normalized_creators"]) == 2
    assert len(summary["normalized_content_items"]) == 2
    assert summary["signals_generated"] == 3
    assert len(summary["signals"]) == 3
    assert summary["normalized_creators"][0]["platform"] == "douyin"
    assert summary["normalized_creators"][1]["platform"] == "xiaohongshu"
    assert "Fixture Preview Report" in summary["report"]
    assert "Night market skewers" in summary["report"]


def test_run_fixture_preview_reports_unsupported_platforms() -> None:
    orchestrator = Orchestrator()

    summary = orchestrator.run_fixture_preview({"bilibili": [{"creator_id": "x"}]})

    assert summary["jobs_started"] == 0
    assert summary["warnings"] == ["Unsupported platform: bilibili"]
    assert summary["persisted"] == {
        "creators": 0,
        "content_items": 0,
        "job_runs": 0,
        "signal_events": 0,
        "metric_snapshots": 0,
    }


def test_run_config_preview_uses_benchmark_groups_example(tmp_path) -> None:
    config_path = tmp_path / "groups.yaml"
    config_path.write_text(
        "groups:\n"
        "  - group_name: ai-growth\n"
        "    platform: douyin\n"
        "    creator_ids: ['creator-1']\n"
        "  - group_name: travel-notes\n"
        "    platform: xiaohongshu\n"
        "    creator_ids: ['creator-1']\n"
    )

    orchestrator = Orchestrator()
    summary = orchestrator.run_config_preview(config_path)

    assert summary["jobs_started"] == 2
    assert summary["benchmark_groups"] == ["ai-growth", "travel-notes"]
    assert len(summary["normalized_creators"]) == 2


def test_run_fixture_preview_persists_preview_results() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine)
    session: Session = session_factory()

    try:
        orchestrator = Orchestrator()
        summary = orchestrator.run_fixture_preview(
            {
                "douyin": [_load_fixture("douyin_creator.json")],
                "xiaohongshu": [_load_fixture("xiaohongshu_creator.json")],
            },
            session=session,
        )

        assert summary["persisted"] == {
            "creators": 2,
            "content_items": 2,
            "job_runs": 2,
            "signal_events": 3,
            # Fixtures carry followers + like_count, so each creator/content
            # gets one snapshot: 2 creators + 2 content = 4.
            "metric_snapshots": 4,
        }
        assert session.query(Creator).count() == 2
        assert session.query(ContentItem).count() == 2
        assert session.query(JobRun).count() == 2
        assert session.query(SignalEvent).count() == 3
        assert {job_run.status for job_run in session.query(JobRun).all()} == {"completed"}
    finally:
        session.close()
