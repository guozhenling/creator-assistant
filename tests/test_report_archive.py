from pathlib import Path

from creator_assistant.storage.report_archive import list_reports, read_report, write_daily_report


def test_write_daily_report_creates_markdown_file(tmp_path: Path) -> None:
    report_path = write_daily_report(tmp_path, "# Daily Intelligence Report")

    assert report_path.exists()
    assert report_path.suffix == ".md"
    assert "Daily Intelligence Report" in report_path.read_text(encoding="utf-8")


def test_list_reports_returns_newest_first(tmp_path: Path) -> None:
    older = tmp_path / "older.md"
    older.write_text("old", encoding="utf-8")
    newer = tmp_path / "newer.md"
    newer.write_text("new", encoding="utf-8")

    rows = list_reports(tmp_path, limit=10)

    assert rows[0].name == "newer.md"
    assert rows[1].name == "older.md"


def test_read_report_rejects_path_traversal(tmp_path: Path) -> None:
    (tmp_path / "safe.md").write_text("safe", encoding="utf-8")

    try:
        read_report(tmp_path, "../unsafe.md")
    except ValueError:
        pass
    else:
        raise AssertionError("Expected read_report to reject path traversal.")
