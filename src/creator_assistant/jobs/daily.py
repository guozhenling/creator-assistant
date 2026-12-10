from pathlib import Path

from creator_assistant.agents.orchestrator import Orchestrator
from creator_assistant.api.ui.formatters import platform_label
from creator_assistant.config import Settings, get_default_benchmark_groups_path, get_default_reports_dir
from creator_assistant.db.session import session_scope
from creator_assistant.storage.report_archive import write_daily_report
from creator_assistant.workbench.types import ProgressCallback


def main(
    config_path: Path | None = None,
    platforms: list[str] | None = None,
    benchmark_group_ids: list[int] | None = None,
    report_dir: Path | None = None,
    progress: ProgressCallback | None = None,
) -> dict:
    settings = Settings()
    orchestrator = Orchestrator()
    with session_scope(settings.database_url) as session:
        summary = orchestrator.run_daily(
            platforms=platforms or ["douyin", "xiaohongshu", "youtube"],
            benchmark_group_ids=benchmark_group_ids or [1],
            session=session,
            config_path=config_path or get_default_benchmark_groups_path(),
            progress=progress,
        )
    report_path = write_daily_report(
        report_dir=report_dir or get_default_reports_dir(),
        report_body=summary["daily_report"],
        report_type="daily",
        source_name="多平台" if not platforms else "、".join(platform_label(platform) for platform in platforms),
        platform_or_vertical="对标",
    )
    summary["report_artifact"] = str(report_path)
    return summary
