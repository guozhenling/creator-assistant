from pathlib import Path

from creator_assistant.agents.orchestrator import Orchestrator
from creator_assistant.jobs.daily import main


def test_daily_run_returns_summary_shape() -> None:
    summary = Orchestrator().run_daily(platforms=["douyin"], benchmark_group_ids=[1])

    assert set(summary) >= {"jobs_started", "signals_generated", "warnings"}


def test_daily_job_main_persists_results(monkeypatch, tmp_path: Path) -> None:
    database_path = tmp_path / "daily-job.db"
    config_path = tmp_path / "groups.yaml"
    report_dir = tmp_path / "reports"
    config_path.write_text("groups:\n  - group_name: ai-growth\n    platform: douyin\n    creator_ids: ['creator-1']\n")
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{database_path}")
    monkeypatch.setenv("RAW_ARCHIVE_DIR", str(tmp_path / "raw"))

    summary = main(
        config_path=config_path,
        platforms=["douyin"],
        benchmark_group_ids=[1],
        report_dir=report_dir,
    )

    assert summary["jobs_started"] == 1
    assert summary["persisted"]["creators"] == 1
    assert summary["persisted"]["content_items"] == 1
    assert summary["persisted"]["signal_events"] >= 1
    assert "Daily Intelligence Report" in summary["daily_report"]
    assert Path(summary["report_artifact"]).exists()
    assert Path(summary["report_artifact"]).parent == report_dir
