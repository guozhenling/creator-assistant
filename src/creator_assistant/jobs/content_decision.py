"""Content decision job entrypoint (Task 7).

Loads benchmark evidence from the DB, runs the deterministic planner, optionally
polishes the copy fields (positioning summary + per-topic hook/titles) via the
LLM enhancement layer, renders a Markdown report, and persists the run + outputs.
Called by the workbench runner inside a worker thread; ``progress`` emits stage
events for the homepage poller.

Pure of the workbench layer: takes a Session + NewAccountBrief, returns a summary
dict. The LLM enhancement layer (``enhance=True``) is opt-in and degrades to the
deterministic template copy on any LLM failure — it never blocks the pipeline.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from creator_assistant.config import get_default_reports_dir
from creator_assistant.content_decision.evidence import load_benchmark_evidence
from creator_assistant.content_decision.llm_enhancer import enhance_content_decision
from creator_assistant.content_decision.planner import build_content_decision
from creator_assistant.content_decision.reporting import render_content_decision_report
from creator_assistant.content_decision.schemas import NewAccountBrief
from creator_assistant.db.repositories import (
    create_content_decision_run,
    save_content_decision_outputs,
)
from creator_assistant.storage.report_archive import write_daily_report
from creator_assistant.workbench.types import ProgressCallback, null_progress

# Stage constants mirrored from the workbench runner (defined as module-level
# strings there to avoid importing the runner here — that would create a cycle:
# runner imports this module for run_content_decision).
STAGE_ANALYZING = "analyzing"
STAGE_WRITING_REPORT = "writing_report"
STAGE_ENHANCING = "enhancing"


def run_content_decision(
    session: Session,
    *,
    brief: NewAccountBrief,
    report_dir: Path | None = None,
    progress: ProgressCallback | None = None,
    enhance: bool = False,
    chat_fn: Callable[..., Any] | None = None,
) -> dict:
    progress = progress or null_progress

    progress(STAGE_ANALYZING, "info", "正在读取对标账号内容和范式证据")
    evidence = load_benchmark_evidence(session, brief)

    progress(
        STAGE_ANALYZING,
        "info",
        "正在生成选题机会池和30天内容日历",
        {"evidence_count": len(evidence)},
    )
    result = build_content_decision(brief, evidence)

    enhanced = False
    if enhance:
        progress(STAGE_ENHANCING, "info", "正在用 LLM 打磨定位与标题文案")
        # chat_fn=None lets the enhancer use the real client; inject a mock for tests.
        result = (
            enhance_content_decision(result, chat_fn=chat_fn)
            if chat_fn is not None
            else enhance_content_decision(result)
        )
        enhanced = True

    progress(STAGE_WRITING_REPORT, "info", "正在写入新账号内容决策报告")
    report_body = render_content_decision_report(result)
    report_path = write_daily_report(
        report_dir or get_default_reports_dir(),
        report_body,
        prefix="content-decision",
        report_type="content_decision",
        source_name=brief.account_name,
        platform_or_vertical=brief.vertical,
    )

    run = create_content_decision_run(session, brief=brief, report_path=str(report_path))
    save_content_decision_outputs(session, run_id=run.run_id, result=result)

    return {
        "run_id": run.run_id,
        "report_artifact": str(report_path),
        "evidence_count": len(evidence),
        "opportunities_count": len(result.opportunities),
        "calendar_items_count": len(result.calendar),
        "positioning_summary": result.positioning_summary,
        "enhanced": enhanced,
        "warnings": result.warnings,
    }
