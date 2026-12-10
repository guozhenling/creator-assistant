from datetime import UTC, datetime
from pathlib import Path

import pytest

from creator_assistant.storage.report_catalog import (
    build_report_filename,
    delete_report,
    describe_report,
    list_report_descriptors,
)


def test_build_report_filename_prefers_chinese() -> None:
    name = build_report_filename(
        "content_decision",
        source_name="AI效率观察",
        platform_or_vertical="AI工具",
        now=datetime(2026, 7, 23, 15, 30, tzinfo=UTC),
    )
    assert name == "新账号内容决策_AI效率观察_AI工具_2026-07-23_1530.md"


def test_build_import_report_filename_includes_platform_source_and_counts() -> None:
    name = build_report_filename(
        "import",
        source_name="乄杺",
        platform_or_vertical="抖音",
        account_count=1,
        content_count=42,
        now=datetime(2026, 7, 23, 15, 30, tzinfo=UTC),
    )
    assert name == "导入报告_抖音_乄杺_1账号_42内容_2026-07-23_1530.md"


def test_describe_report_infers_type_and_title_from_chinese_filename(tmp_path: Path) -> None:
    report = tmp_path / "本地视频拆解_乄杺的抖音_2026-07-23_1530.md"
    report.write_text("# report", encoding="utf-8")
    descriptor = describe_report(report)
    assert descriptor.title == "本地视频拆解：乄杺的抖音"
    assert descriptor.report_type == "local_video"
    assert descriptor.report_type_label == "本地视频拆解报告"
    assert descriptor.name == report.name
    assert descriptor.size_bytes > 0


def test_describe_import_report_infers_readable_title(tmp_path: Path) -> None:
    report = tmp_path / "导入报告_抖音_乄杺_1账号_42内容_2026-07-23_1530.md"
    report.write_text("# report", encoding="utf-8")
    descriptor = describe_report(report)
    assert descriptor.title == "导入报告：抖音 / 乄杺 / 1账号 / 42内容"
    assert descriptor.source_name == "乄杺"


def test_list_report_descriptors_handles_legacy_reports(tmp_path: Path) -> None:
    legacy = tmp_path / "daily-report-20260723T153000Z.md"
    legacy.write_text("# old", encoding="utf-8")
    reports = list_report_descriptors(tmp_path)
    assert reports[0].report_type == "daily"
    assert reports[0].title == "每日对标报告"


def test_delete_report_physically_deletes_only_markdown_inside_report_dir(tmp_path: Path) -> None:
    report = tmp_path / "每日对标报告_抖音_AI工具_2026-07-23_1530.md"
    report.write_text("# report", encoding="utf-8")
    deleted = delete_report(tmp_path, report.name)
    assert deleted == report.resolve()
    assert not report.exists()


def test_delete_report_rejects_path_traversal(tmp_path: Path) -> None:
    outside = tmp_path.parent / "outside.md"
    outside.write_text("# outside", encoding="utf-8")
    with pytest.raises(ValueError):
        delete_report(tmp_path, "../outside.md")
    assert outside.exists()
