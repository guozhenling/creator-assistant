"""Serializers for workbench task observation models.

Turns ORM rows into the flat JSON shapes the workbench API and pages consume.
Staleness is derived on read: a ``running`` task whose ``updated_at`` is older
than ``STALE_AFTER_SECONDS`` is reported as ``stale``.
"""

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from creator_assistant.db.models import WorkbenchTask, WorkbenchTaskEvent
from creator_assistant.db.workbench_repositories import STALE_AFTER_SECONDS, sanitize_workbench_event_details


def _iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.isoformat()


def _effective_status(task: WorkbenchTask) -> str:
    """Report ``stale`` for a running task that has not updated recently."""
    if task.status == "running" and task.updated_at is not None:
        updated = task.updated_at
        if updated.tzinfo is None:
            updated = updated.replace(tzinfo=UTC)
        age = (datetime.now(UTC) - updated).total_seconds()
        if age > STALE_AFTER_SECONDS:
            return "stale"
    return task.status


def _detail_value(details: dict[str, Any], *keys: str) -> Any | None:
    for key in keys:
        if key in details:
            return details[key]
    return None


def _safe_text(value: Any) -> str | None:
    if value is None:
        return None
    sanitized = sanitize_workbench_event_details({"message": str(value)}) or {}
    return sanitized.get("message")


def _retry_summary(task: WorkbenchTask) -> dict[str, Any]:
    payload = dict(task.result_payload or {})
    history = payload.get("retry_history")
    if not isinstance(history, list):
        history = []
    safe_history = [
        sanitize_workbench_event_details(item) if isinstance(item, dict) else {"value": _safe_text(item)}
        for item in history
    ]
    safe_history = [item or {} for item in safe_history]
    return {"count": len(safe_history), "history": safe_history}


def _artifact_summaries(value: Any) -> list[dict[str, Any]]:
    summaries: list[dict[str, Any]] = []
    seen: set[tuple[Any, ...]] = set()

    def visit(item: Any) -> None:
        if isinstance(item, dict):
            path = item.get("path")
            if isinstance(path, str) and path:
                summary: dict[str, Any] = {"path": path}
                for key in ("size", "size_bytes", "mtime"):
                    if item.get(key) is not None:
                        summary["size" if key == "size_bytes" else key] = item[key]
                metadata = item.get("metadata_summary", item.get("metadata"))
                if isinstance(metadata, dict):
                    summary["metadata"] = sanitize_workbench_event_details(metadata) or {}
                path_obj = Path(path)
                if path_obj.is_file():
                    stat = path_obj.stat()
                    summary.setdefault("size", stat.st_size)
                    summary.setdefault("mtime", datetime.fromtimestamp(stat.st_mtime, UTC).isoformat())
                identity = (summary.get("path"), summary.get("size"), summary.get("mtime"))
                if identity not in seen:
                    seen.add(identity)
                    summaries.append(summary)
            for child in item.values():
                if isinstance(child, (dict, list, tuple)):
                    visit(child)
        elif isinstance(item, (list, tuple)):
            for child in item:
                visit(child)

    visit(value)
    return summaries


def serialize_workbench_task_brief(task: WorkbenchTask) -> dict:
    """A light row for task lists: no events or artifacts."""
    return {
        "task_id": task.task_id,
        "task_type": task.task_type,
        "status": _effective_status(task),
        "stage": task.stage,
        "progress_message": _safe_text(task.progress_message),
        "error_message": _safe_text(task.error_message),
        "submitted_at": _iso(task.submitted_at),
        "started_at": _iso(task.started_at),
        "finished_at": _iso(task.finished_at),
        "updated_at": _iso(task.updated_at),
    }


def serialize_workbench_task(task: WorkbenchTask, *, session=None) -> dict:  # noqa: ARG001 - kept for API symmetry
    status = _effective_status(task)
    result_summary = _result_summary(task)
    retries = _retry_summary(task)
    return {
        "task_id": task.task_id,
        "task_type": task.task_type,
        "status": status,
        "persisted_status": task.status,
        "stage": task.stage,
        "current_stage": task.stage or "validating",
        "input_summary": sanitize_workbench_event_details(task.input_summary) or {},
        "progress_message": _safe_text(task.progress_message),
        "result_summary": sanitize_workbench_event_details(result_summary) if result_summary is not None else None,
        "error_code": task.error_code,
        "error_message": _safe_text(task.error_message),
        "error_payload": sanitize_workbench_event_details(task.error_payload) or {},
        "artifacts": sanitize_workbench_event_details(task.artifacts) or {},
        "artifact_summary": _artifact_summaries(task.artifacts),
        "warnings": sanitize_workbench_event_details({"warnings": task.warnings or []}).get("warnings", []),
        "submitted_at": _iso(task.submitted_at),
        "started_at": _iso(task.started_at),
        "cancel_requested_at": _iso(task.cancel_requested_at),
        "finished_at": _iso(task.finished_at),
        "updated_at": _iso(task.updated_at),
        "retry_count": retries["count"],
        "retries": retries,
    }


def _result_summary(task: WorkbenchTask) -> dict | None:
    if not task.result_payload:
        return None
    payload = task.result_payload
    persisted = payload.get("persisted") or {}
    # Multimodal analysis has no persisted/report_artifact — surface its counts.
    if task.task_type == "multimodal_analysis":
        return {
            "created": payload.get("created"),
            "failed": payload.get("failed"),
            "skipped": payload.get("skipped"),
            "total": payload.get("total"),
        }
    if task.task_type == "cover_paradigm_analysis":
        return {
            "analyzed": payload.get("analyzed"),
            "failed": payload.get("failed"),
            "skipped": payload.get("skipped"),
            "account_paradigms": payload.get("account_paradigms"),
            "vertical_paradigms": payload.get("vertical_paradigms"),
        }
    return {
        "jobs_started": payload.get("jobs_started"),
        "signals_generated": payload.get("signals_generated"),
        "persisted": persisted,
        "report_artifact": payload.get("report_artifact"),
    }


def serialize_workbench_task_event(event: WorkbenchTaskEvent) -> dict:
    details = sanitize_workbench_event_details(event.details) or {}
    # Keep event consumers safe when older stages omit optional progress keys.
    # These additive nulls preserve the existing event payload while allowing
    # clients to scan heterogeneous task events without key errors.
    details.setdefault("page_no", None)
    details.setdefault("attempt", None)
    details.setdefault("error_code", None)
    details.setdefault("event_type", "stage_progress")
    provider_diagnostic = details.get("provider_diagnostic")
    if isinstance(provider_diagnostic, dict):
        raw_provider_diagnostic = provider_diagnostic
        provider_diagnostic = {
            "status": raw_provider_diagnostic.get("status") or ("error" if event.level == "error" else "ok"),
            "request_mode": raw_provider_diagnostic.get("request_mode"),
            "http_status": raw_provider_diagnostic.get("http_status"),
        }
        for key in ("provider", "model"):
            if raw_provider_diagnostic.get(key) is not None:
                provider_diagnostic[key] = raw_provider_diagnostic[key]
    file_summary = details.get("file_summary")
    if not isinstance(file_summary, dict) and isinstance(details.get("file"), dict):
        file_summary = details["file"]
    details.pop("provider_diagnostic", None)
    details.pop("file_summary", None)
    return {
        "event_id": event.id,
        "task_id": event.task_id,
        "timestamp": _iso(event.timestamp),
        "level": event.level,
        "stage": event.stage,
        "message": _safe_text(event.message),
        "details": details,
        "current": _detail_value(details, "current", "progress_current"),
        "total": _detail_value(details, "total", "progress_total"),
        "attempt": _detail_value(details, "attempt", "attempt_no"),
        "retryable": _detail_value(details, "retryable"),
        "provider_diagnostic": provider_diagnostic,
        "file_summary": file_summary,
    }
