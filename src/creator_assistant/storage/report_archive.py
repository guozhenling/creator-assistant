from datetime import UTC, datetime
from pathlib import Path


def write_daily_report(
    report_dir: Path,
    report_body: str,
    prefix: str = "daily-report",
    *,
    report_type: str | None = None,
    source_name: str | None = None,
    platform_or_vertical: str | None = None,
    account_count: int | None = None,
    content_count: int | None = None,
) -> Path:
    report_dir.mkdir(parents=True, exist_ok=True)
    if report_type:
        from creator_assistant.storage.report_catalog import build_report_filename

        report_path = report_dir / build_report_filename(
            report_type,
            source_name=source_name,
            platform_or_vertical=platform_or_vertical,
            account_count=account_count,
            content_count=content_count,
        )
    else:
        timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        report_path = report_dir / f"{prefix}-{timestamp}.md"
    report_path.write_text(report_body, encoding="utf-8")
    return report_path


def list_reports(report_dir: Path, limit: int = 20) -> list[Path]:
    if not report_dir.exists():
        return []

    return sorted(
        (path for path in report_dir.glob("*.md") if path.is_file()),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )[:limit]


def read_report(report_dir: Path, report_name: str) -> tuple[Path, str]:
    report_path = (report_dir / report_name).resolve()
    if report_path.parent != report_dir.resolve():
        raise ValueError("Invalid report path.")
    return report_path, report_path.read_text(encoding="utf-8")
