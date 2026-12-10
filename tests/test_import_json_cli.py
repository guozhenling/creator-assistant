import json
from pathlib import Path

from creator_assistant.jobs.import_json_cli import build_parser, main


def test_import_json_cli_parser_accepts_path_and_report_dir() -> None:
    parser = build_parser()

    args = parser.parse_args(
        [
            "/tmp/payloads.json",
            "--report-dir",
            "/tmp/reports",
        ]
    )

    assert args.import_path == Path("/tmp/payloads.json")
    assert args.report_dir == Path("/tmp/reports")


def test_import_json_cli_main_prints_json_summary(monkeypatch, tmp_path: Path, capsys) -> None:
    database_path = tmp_path / "import-cli.db"
    import_path = tmp_path / "payloads.json"
    report_dir = tmp_path / "reports"
    import_path.write_text(
        json.dumps(
            {
                "douyin": [
                    {
                        "platform": "douyin",
                        "creator": {
                            "external_id": "douyin_123456",
                            "display_name": "Street Food Lab",
                            "followers": 128400,
                        },
                        "posts": [
                            {
                                "external_id": "video_1001",
                                "title": "Night market skewers",
                                "like_count": 3421,
                            }
                        ],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{database_path}")
    monkeypatch.setenv("RAW_ARCHIVE_DIR", str(tmp_path / "raw"))

    exit_code = main([str(import_path), "--report-dir", str(report_dir)])

    assert exit_code == 0
    body = json.loads(capsys.readouterr().out)
    assert body["jobs_started"] == 1
    assert Path(body["report_artifact"]).exists()
