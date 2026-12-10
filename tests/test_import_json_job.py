import json
from pathlib import Path

from creator_assistant.jobs.import_json import main


def test_import_json_job_persists_and_exports_report(monkeypatch, tmp_path: Path) -> None:
    database_path = tmp_path / "import-job.db"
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

    summary = main(import_path=import_path, report_dir=report_dir)

    assert summary["jobs_started"] == 1
    assert summary["persisted"]["creators"] == 1
    assert summary["persisted"]["signal_events"] >= 1
    assert summary["import_path"] == str(import_path)
    report_path = Path(summary["report_artifact"])
    assert report_path.exists()
    assert report_path.name.startswith("导入报告_抖音_Street_Food_Lab_1账号_1内容_")
    report_body = report_path.read_text(encoding="utf-8")
    assert "# 对标数据导入洞察报告" in report_body
    assert "## 导入摘要" in report_body
    assert "## 高表现内容 Top 10" in report_body
    assert "Night market skewers" in report_body
    assert "建议下一步" in report_body


def test_import_json_job_uses_explicit_source_name_for_multi_account_report(monkeypatch, tmp_path: Path) -> None:
    database_path = tmp_path / "import-job-source.db"
    import_path = tmp_path / "temporary-upload.json"
    report_dir = tmp_path / "reports"
    import_path.write_text(
        json.dumps(
            {
                "douyin": [
                    {
                        "platform": "douyin",
                        "creator": {
                            "external_id": "douyin_1",
                            "display_name": "账号一",
                        },
                        "posts": [{"external_id": "video_1", "title": "内容一", "like_count": 10}],
                    },
                    {
                        "platform": "douyin",
                        "creator": {
                            "external_id": "douyin_2",
                            "display_name": "账号二",
                        },
                        "posts": [{"external_id": "video_2", "title": "内容二", "like_count": 20}],
                    },
                ]
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{database_path}")
    monkeypatch.setenv("RAW_ARCHIVE_DIR", str(tmp_path / "raw"))

    summary = main(import_path=import_path, report_dir=report_dir, source_name="douyin_export")

    report_path = Path(summary["report_artifact"])
    assert report_path.exists()
    assert "douyin_export" in report_path.name
    assert "temporary-upload" not in report_path.name
    assert "2账号_2内容" in report_path.name
