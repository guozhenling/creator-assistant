from pathlib import Path

from creator_assistant.agents.orchestrator import Orchestrator


def test_orchestrator_returns_run_summary() -> None:
    orchestrator = Orchestrator()
    summary = orchestrator.run_daily(platforms=["douyin", "xiaohongshu"], benchmark_group_ids=[1])

    assert "jobs_started" in summary
    assert "signals_generated" in summary


def test_run_daily_filters_groups_by_platform_and_index(tmp_path: Path) -> None:
    config_path = tmp_path / "groups.yaml"
    config_path.write_text(
        "groups:\n"
        "  - group_name: ai-growth\n"
        "    platform: douyin\n"
        "    creator_ids: ['creator-1']\n"
        "  - group_name: travel-notes\n"
        "    platform: xiaohongshu\n"
        "    creator_ids: ['creator-1']\n"
        "  - group_name: ignored-group\n"
        "    platform: douyin\n"
        "    creator_ids: ['creator-2']\n"
    )

    summary = Orchestrator().run_daily(
        platforms=["douyin"],
        benchmark_group_ids=[1],
        config_path=config_path,
    )

    assert summary["jobs_started"] == 1
    assert summary["benchmark_groups"] == ["ai-growth"]
    assert all(creator["platform"] == "douyin" for creator in summary["normalized_creators"])
