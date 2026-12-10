import json
from pathlib import Path

from creator_assistant.jobs.daily_cli import build_parser, main


def test_daily_cli_parser_accepts_repeated_flags() -> None:
    parser = build_parser()

    args = parser.parse_args(
        [
            "--config-path",
            "/tmp/groups.yaml",
            "--report-dir",
            "/tmp/reports",
            "--platform",
            "douyin",
            "--platform",
            "xiaohongshu",
            "--benchmark-group-id",
            "1",
            "--benchmark-group-id",
            "2",
        ]
    )

    assert args.config_path == Path("/tmp/groups.yaml")
    assert args.report_dir == Path("/tmp/reports")
    assert args.platforms == ["douyin", "xiaohongshu"]
    assert args.benchmark_group_ids == [1, 2]


def test_daily_cli_main_prints_json_summary(monkeypatch, tmp_path: Path, capsys) -> None:
    database_path = tmp_path / "cli-job.db"
    config_path = tmp_path / "groups.yaml"
    report_dir = tmp_path / "reports"
    config_path.write_text("groups:\n  - group_name: ai-growth\n    platform: douyin\n    creator_ids: ['creator-1']\n")
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{database_path}")
    monkeypatch.setenv("RAW_ARCHIVE_DIR", str(tmp_path / "raw"))

    exit_code = main(
        [
            "--config-path",
            str(config_path),
            "--platform",
            "douyin",
            "--benchmark-group-id",
            "1",
            "--report-dir",
            str(report_dir),
        ]
    )

    assert exit_code == 0
    captured = capsys.readouterr()
    body = json.loads(captured.out)
    assert body["jobs_started"] == 1
    assert body["persisted"]["creators"] == 1
    assert Path(body["report_artifact"]).exists()
