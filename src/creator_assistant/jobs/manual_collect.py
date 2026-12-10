from pathlib import Path

from creator_assistant.agents.orchestrator import Orchestrator
from creator_assistant.config import Settings, get_default_reports_dir
from creator_assistant.db.session import session_scope
from creator_assistant.storage.report_archive import write_daily_report
from creator_assistant.workbench.types import ProgressCallback


def main(
    platform: str,
    creator_ids: list[str],
    report_dir: Path | None = None,
    progress: ProgressCallback | None = None,
) -> dict:
    settings = Settings()
    orchestrator = Orchestrator()
    with session_scope(settings.database_url) as session:
        summary = orchestrator.run_manual_collect(
            platform=platform,
            creator_ids=creator_ids,
            session=session,
            progress=progress,
        )

    report_path = write_daily_report(
        report_dir=report_dir or get_default_reports_dir(),
        report_body=summary["report"],
        prefix="manual-collect-report",
    )
    summary["report_artifact"] = str(report_path)
    return summary
