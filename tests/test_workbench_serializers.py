from __future__ import annotations

from datetime import UTC, datetime, timedelta

from creator_assistant.db.models import WorkbenchTask
from creator_assistant.db.workbench_repositories import (
    STALE_AFTER_SECONDS,
    append_workbench_task_event,
    list_workbench_task_events,
)
from creator_assistant.workbench.serializers import (
    serialize_workbench_task,
    serialize_workbench_task_event,
)


def _task(task_id: str = "task-1", **overrides) -> WorkbenchTask:
    values = {
        "task_id": task_id,
        "task_type": "daily_job",
        "status": "queued",
        "stage": "validating",
        "input_payload": {},
        "input_summary": {},
        "submitted_at": datetime.now(UTC),
        "updated_at": datetime.now(UTC),
    }
    values.update(overrides)
    return WorkbenchTask(**values)


def test_serialized_task_exposes_flat_status_fields(db_session) -> None:
    task = _task()
    db_session.add(task)
    db_session.flush()

    payload = serialize_workbench_task(task, session=db_session)

    assert payload["task_id"] == "task-1"
    assert payload["status"] == "queued"
    assert payload["current_stage"] == "validating"
    assert payload["result_summary"] is None
    assert payload["retry_count"] == 0
    assert payload["artifact_summary"] == []


def test_running_task_without_recent_update_is_reported_stale(db_session) -> None:
    task = _task(
        status="running",
        updated_at=datetime.now(UTC) - timedelta(seconds=STALE_AFTER_SECONDS + 5),
    )
    db_session.add(task)
    db_session.flush()

    payload = serialize_workbench_task(task, session=db_session)

    assert payload["status"] == "stale"
    assert payload["persisted_status"] == "running"


def test_result_summary_is_specialised_per_task_type(db_session) -> None:
    task = _task(
        task_type="multimodal_analysis",
        status="succeeded",
        result_payload={"created": 3, "failed": 1, "skipped": 0, "total": 4},
    )
    db_session.add(task)
    db_session.flush()

    payload = serialize_workbench_task(task, session=db_session)

    assert payload["result_summary"] == {"created": 3, "failed": 1, "skipped": 0, "total": 4}


def test_event_details_are_sanitized_and_secrets_redacted(db_session) -> None:
    db_session.add(_task())
    db_session.flush()
    append_workbench_task_event(
        db_session,
        "task-1",
        level="info",
        stage="collecting",
        message="fetching profile",
        details={"api_key": "sk-secret-value", "current": 1, "total": 3},
    )
    db_session.flush()

    event = list_workbench_task_events(db_session, "task-1")[0]
    payload = serialize_workbench_task_event(event)

    assert payload["current"] == 1
    assert payload["total"] == 3
    assert "sk-secret-value" not in str(payload)
