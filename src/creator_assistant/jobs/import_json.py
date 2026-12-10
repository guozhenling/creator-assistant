from pathlib import Path

from creator_assistant.agents.orchestrator import Orchestrator
from creator_assistant.agents.reporting import build_import_insight_report
from creator_assistant.config import Settings, get_default_reports_dir
from creator_assistant.db.session import session_scope
from creator_assistant.importers.json_import import load_payloads_by_platform
from creator_assistant.storage.report_archive import write_daily_report


def main(
    import_path: Path,
    report_dir: Path | None = None,
    source_name: str | None = None,
) -> dict:
    settings = Settings()
    orchestrator = Orchestrator()
    payloads_by_platform = load_payloads_by_platform(import_path)
    with session_scope(settings.database_url) as session:
        summary = orchestrator.run_fixture_preview(payloads_by_platform, session=session)

    report = build_import_insight_report(
        summary,
        source_name=source_name or import_path.stem,
    )
    report_path = write_daily_report(
        report_dir=report_dir or get_default_reports_dir(),
        report_body=report.body,
        prefix="import-report",
        report_type="import",
        source_name=report.filename_source,
        platform_or_vertical=report.platform_label,
        account_count=report.account_count,
        content_count=report.content_count,
    )
    summary["import_path"] = str(import_path)
    summary["report_artifact"] = str(report_path)
    summary["report_title"] = report.display_title
    summary["report_stats"] = {
        "accounts": report.account_count,
        "content_items": report.content_count,
        "signals": report.signal_count,
        "warnings": report.warning_count,
    }
    return summary
