"""WorkbenchTaskRunner: turns a homepage submit into an observable background task.

Submit creates a task row + initial event, spawns a daemon thread that runs
the orchestrator with a progress callback (writing events + stage transitions
and committing so pollers see progress), and returns the task id immediately.
Single-active-task guard: a second submit while a task is still in flight
reattaches to the existing task instead of spawning a duplicate worker.
"""

from __future__ import annotations

from datetime import UTC, datetime
import inspect
from pathlib import Path
import re
import threading
import traceback
from typing import Any
import uuid

from sqlalchemy.orm import Session

from creator_assistant.agents.orchestrator import Orchestrator
from creator_assistant.config import Settings, get_default_benchmark_groups_path, get_default_reports_dir
from creator_assistant.content_decision.schemas import NewAccountBrief
from creator_assistant.db.repositories import create_job_run, finish_job_run
from creator_assistant.db.session import session_scope
from creator_assistant.db.workbench_repositories import (
    DEFAULT_WORKBENCH_EVENT_LIMIT,
    append_workbench_task_event,
    clear_workbench_task_error,
    create_workbench_task,
    fail_stale_running_tasks,
    list_workbench_task_events,
    update_workbench_task,
)
from creator_assistant.jobs.content_decision import run_content_decision
from creator_assistant.platforms.live_collect import LiveCollectError
from creator_assistant.storage.report_archive import write_daily_report
from creator_assistant.workbench.types import ProgressCallback

# Stages normalized across both task types (spec §18.2).
STAGE_VALIDATING = "validating"
STAGE_COLLECTING = "collecting"
STAGE_NORMALIZING = "normalizing"
STAGE_ANALYZING = "analyzing"
STAGE_WRITING_REPORT = "writing_report"
STAGE_COMPLETED = "completed"


class WorkbenchTaskRunner:
    """Spawns and observes background workbench tasks.

    A single shared instance is used by the API layer; the in-process worker
    threads it spawns are daemons, so they never block process exit.
    """

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings
        # task_id -> threading.Event, set when the worker reaches a terminal state.
        self._completion_events: dict[str, threading.Event] = {}
        self._lock = threading.Lock()
        self._startup_recovery_checked = False

    @property
    def _database_url(self) -> str:
        # Read fresh on each use so process-wide env changes (e.g. tests) take
        # effect; constructing the runner does not pin the database URL.
        return (self._settings or Settings()).database_url

    # ------------------------------------------------------------------ submit

    def submit_daily_job(
        self,
        *,
        platforms: list[str] | None,
        benchmark_group_ids: list[int] | None,
        report_dir: Path | None = None,
        config_path: Path | None = None,
    ) -> dict:
        platforms = platforms or ["douyin", "xiaohongshu", "youtube"]
        benchmark_group_ids = benchmark_group_ids or [1]
        input_payload = {
            "platforms": platforms,
            "benchmark_group_ids": benchmark_group_ids,
            "report_dir": str(report_dir) if report_dir else None,
            "config_path": str(config_path) if config_path else None,
        }
        input_summary = {
            "platforms": platforms,
            "benchmark_group_ids": benchmark_group_ids,
        }
        return self._submit(
            task_type="daily_job",
            input_payload=input_payload,
            input_summary=input_summary,
            worker=self._run_daily_job,
            worker_kwargs={
                "platforms": platforms,
                "benchmark_group_ids": benchmark_group_ids,
                "report_dir": report_dir,
                "config_path": config_path,
            },
            kickoff_message="任务已创建，等待执行 Daily Job",
        )

    def submit_manual_collect(
        self,
        *,
        platform: str,
        creator_ids: list[str],
        report_dir: Path | None = None,
    ) -> dict:
        input_payload = {
            "platform": platform,
            "creator_ids": creator_ids,
            "report_dir": str(report_dir) if report_dir else None,
        }
        input_summary = {
            "platform": platform,
            "creator_ids": creator_ids,
        }
        return self._submit(
            task_type="manual_collect",
            input_payload=input_payload,
            input_summary=input_summary,
            worker=self._run_manual_collect,
            worker_kwargs={
                "platform": platform,
                "creator_ids": creator_ids,
                "report_dir": report_dir,
            },
            kickoff_message=f"任务已创建，等待采集 {platform} 账号",
        )

    def submit_content_decision(self, *, brief: NewAccountBrief, enhance: bool = False) -> dict:
        """Queue a new-account content decision task from a validated brief."""
        input_payload = brief.model_dump()
        input_summary = {
            "account_name": brief.account_name,
            "vertical": brief.vertical,
            "platforms": brief.platforms,
        }
        return self._submit(
            task_type="content_decision",
            input_payload=input_payload,
            input_summary=input_summary,
            worker=self._run_content_decision,
            worker_kwargs={"brief": brief, "enhance": enhance},
            kickoff_message=f"任务已创建，等待生成「{brief.account_name}」新账号内容决策",
        )

    def submit_multimodal_analysis(
        self,
        *,
        platform: str,
        creator_id: str,
        limit: int,
        strategy: str,
        modalities: list[str],
        skip_existing: bool,
        generate_assets: bool,
    ) -> dict:
        """Queue a multimodal analysis task for one creator's imported content."""
        input_payload = {
            "platform": platform,
            "creator_id": creator_id,
            "limit": limit,
            "strategy": strategy,
            "modalities": modalities,
            "skip_existing": skip_existing,
            "generate_assets": generate_assets,
        }
        input_summary = {"platform": platform, "creator_id": creator_id, "limit": limit}
        return self._submit(
            task_type="multimodal_analysis",
            input_payload=input_payload,
            input_summary=input_summary,
            worker=self._run_multimodal_analysis,
            worker_kwargs={
                "platform": platform,
                "creator_id": creator_id,
                "limit": limit,
                "strategy": strategy,
                "modalities": modalities,
                "skip_existing": skip_existing,
                "generate_assets": generate_assets,
            },
            kickoff_message=f"任务已创建，等待对 {creator_id} 做多模态分析",
        )

    def submit_cover_paradigm_analysis(
        self,
        *,
        scope: str,
        platforms: list[str],
        creator_ids: list[str],
        benchmark_group_ids: list[int],
        vertical: str | None,
        items_per_creator: int,
        template_count: int,
        include_metrics: bool,
        skip_existing: bool,
    ) -> dict:
        """Queue multimodal cover-semantics aggregation for accounts or a vertical."""
        input_payload = {
            "scope": scope,
            "platforms": platforms,
            "creator_ids": creator_ids,
            "benchmark_group_ids": benchmark_group_ids,
            "vertical": vertical,
            "items_per_creator": items_per_creator,
            "template_count": template_count,
            "include_metrics": include_metrics,
            "skip_existing": skip_existing,
        }
        input_summary = {
            "scope": scope,
            "platforms": platforms,
            "creator_ids": creator_ids,
            "benchmark_group_ids": benchmark_group_ids,
            "vertical": vertical,
        }
        return self._submit(
            task_type="cover_paradigm_analysis",
            input_payload=input_payload,
            input_summary=input_summary,
            worker=self._run_cover_paradigm_analysis,
            worker_kwargs=input_payload,
            kickoff_message="任务已创建，等待执行封面范式分析",
        )

    def submit_local_video_analysis(
        self,
        *,
        video_path: Path,
        original_filename: str,
        mime_type: str,
        file_size_bytes: int,
        base64_size_bytes: int,
        source_platform: str | None,
        title: str | None,
        source_note: str | None,
        tags: list[str],
        analysis_mode: str,
        fps: float,
        media_resolution: str,
        generate_assets: bool,
        retain_video: bool,
    ) -> dict:
        """Queue a local-video analysis task for one uploaded video."""
        input_payload = {
            "video_path": str(video_path),
            "original_filename": original_filename,
            "mime_type": mime_type,
            "file_size_bytes": file_size_bytes,
            "base64_size_bytes": base64_size_bytes,
            "source_platform": source_platform,
            "title": title,
            "source_note": source_note,
            "tags": tags,
            "analysis_mode": analysis_mode,
            "fps": fps,
            "media_resolution": media_resolution,
            "generate_assets": generate_assets,
            "retain_video": retain_video,
        }
        input_summary = {
            "filename": original_filename,
            "title": title,
            "analysis_mode": analysis_mode,
        }
        return self._submit(
            task_type="local_video_analysis",
            input_payload=input_payload,
            input_summary=input_summary,
            worker=self._run_local_video_analysis,
            worker_kwargs={
                "video_path": video_path,
                "original_filename": original_filename,
                "mime_type": mime_type,
                "file_size_bytes": file_size_bytes,
                "base64_size_bytes": base64_size_bytes,
                "source_platform": source_platform,
                "title": title,
                "source_note": source_note,
                "tags": tags,
                "analysis_mode": analysis_mode,
                "fps": fps,
                "media_resolution": media_resolution,
                "generate_assets": generate_assets,
                "retain_video": retain_video,
            },
            kickoff_message=f"任务已创建，等待分析本地视频 {original_filename}",
        )

    def _submit(
        self,
        *,
        task_type: str,
        input_payload: dict[str, Any],
        input_summary: dict[str, Any],
        worker: Any,
        worker_kwargs: dict[str, Any],
        kickoff_message: str,
        kickoff_details: dict[str, Any] | None = None,
    ) -> dict:
        database_url = self._database_url

        self._ensure_startup_recovery()
        # Single-active-task guard: if a task is still in flight, reattach to it
        # rather than spawning a duplicate worker (spec §9.3 "one active truth").
        with session_scope(database_url) as session:
            fail_stale_running_tasks(session)
            active = _get_active_task(session)
            if active is not None:
                return _serialize_with_events(session, active)

            task_id = uuid.uuid4().hex
            create_workbench_task(
                session,
                task_id=task_id,
                task_type=task_type,
                input_payload=input_payload,
                input_summary=input_summary,
            )
            hierarchy_details = None
            append_workbench_task_event(
                session,
                task_id=task_id,
                level="info",
                stage=STAGE_VALIDATING,
                message=kickoff_message,
                details=_merge_workbench_event_details(hierarchy_details, kickoff_details),
            )

        completion_event = threading.Event()
        with self._lock:
            self._completion_events[task_id] = completion_event

        thread = threading.Thread(
            target=self._worker_main,
            name=f"workbench-{task_type}-{task_id[:8]}",
            args=(task_id, task_type, worker, worker_kwargs, completion_event),
            daemon=True,
        )
        thread.start()
        return self.get_task(task_id)

    # ------------------------------------------------------------------ worker

    def _worker_main(
        self,
        task_id: str,
        task_type: str,
        worker: Any,
        worker_kwargs: dict[str, Any],
        completion_event: threading.Event,
    ) -> None:
        try:
            self._raise_if_cancel_requested(task_id)
            worker(task_id, **worker_kwargs)
        except TaskCancelledError:
            self._record_cancelled(task_id)
        except Exception as exc:  # noqa: BLE001 - runner must always record a failure
            self._record_failure(task_id, exc)
        finally:
            completion_event.set()
            with self._lock:
                self._completion_events.pop(task_id, None)

    def _make_progress(
        self,
        session: Session,
        task_id: str,
        *,
        base_details: dict[str, Any] | None = None,
    ) -> ProgressCallback:
        hierarchy_details = None

        def _emit(stage: str, level: str, message: str, details: dict | None = None) -> None:
            self._raise_if_cancel_requested(task_id)
            update_workbench_task(
                session,
                task_id,
                stage=stage,
                progress_message=message,
                status="running",
                started_at=datetime.now(UTC),
                bump_updated_at=True,
            )
            append_workbench_task_event(
                session,
                task_id,
                level=level,
                stage=stage,
                message=message,
                details=_merge_workbench_event_details(
                    hierarchy_details,
                    _merge_details(base_details, details),
                ),
            )
            session.commit()

        return _emit

    def _raise_if_cancel_requested(self, task_id: str) -> None:
        with session_scope(self._database_url) as session:
            task = _get_task(session, task_id)
            if task is not None and task.cancel_requested_at is not None:
                raise TaskCancelledError("任务已取消")

    def _run_daily_job(
        self,
        task_id: str,
        *,
        platforms: list[str],
        benchmark_group_ids: list[int],
        report_dir: Path | None,
        config_path: Path | None,
    ) -> None:
        database_url = self._database_url
        orchestrator = Orchestrator()
        with session_scope(database_url) as session:
            progress = self._make_progress(session, task_id)
            _mark_running(session, task_id)
            job_run = create_job_run(
                session,
                job_name=f"workbench:daily:{task_id[:8]}",
                job_type="workbench_daily_job",
                details={"task_id": task_id, "platforms": platforms, "benchmark_group_ids": benchmark_group_ids},
            )
            summary = orchestrator.run_daily(
                platforms=platforms,
                benchmark_group_ids=benchmark_group_ids,
                session=session,
                config_path=config_path or get_default_benchmark_groups_path(),
                progress=progress,
            )
            finish_job_run(
                session,
                job_run,
                status="completed",
                details={
                    "signals_generated": summary.get("signals_generated"),
                    "warnings": summary.get("warnings", []),
                },
            )

        report_path = write_daily_report(
            report_dir=report_dir or get_default_reports_dir(),
            report_body=summary["daily_report"],
            report_type="daily",
            source_name="多平台" if not platforms else "、".join(platforms),
            platform_or_vertical="对标",
        )
        summary["report_artifact"] = str(report_path)
        self._record_success(task_id, summary, report_path)

    def _run_manual_collect(
        self,
        task_id: str,
        *,
        platform: str,
        creator_ids: list[str],
        report_dir: Path | None,
    ) -> None:
        database_url = self._database_url
        orchestrator = Orchestrator()
        with session_scope(database_url) as session:
            progress = self._make_progress(session, task_id)
            _mark_running(session, task_id)
            job_run = create_job_run(
                session,
                job_name=f"workbench:collect:{task_id[:8]}",
                job_type="workbench_manual_collect",
                details={"task_id": task_id, "platform": platform, "creator_ids": creator_ids},
            )
            summary = orchestrator.run_manual_collect(
                platform=platform,
                creator_ids=creator_ids,
                session=session,
                progress=progress,
            )
            finish_job_run(
                session,
                job_run,
                status="completed",
                details={
                    "signals_generated": summary.get("signals_generated"),
                    "warnings": summary.get("warnings", []),
                },
            )

        report_path = write_daily_report(
            report_dir=report_dir or get_default_reports_dir(),
            report_body=summary["report"],
            prefix="manual-collect-report",
            report_type="import",
            source_name=f"{platform}采集",
        )
        summary["report_artifact"] = str(report_path)
        self._record_success(task_id, summary, report_path)

    def _run_content_decision(
        self,
        task_id: str,
        *,
        brief: NewAccountBrief,
        enhance: bool = False,
    ) -> None:
        database_url = self._database_url
        with session_scope(database_url) as session:
            progress = self._make_progress(session, task_id)
            _mark_running(session, task_id)
            report_dir = Path(brief.report_dir) if brief.report_dir else None
            summary = run_content_decision(
                session,
                brief=brief,
                report_dir=report_dir,
                progress=progress,
                enhance=enhance,
            )
            session.commit()

        self._record_success(
            task_id,
            summary,
            Path(summary["report_artifact"]),
        )

    def _run_multimodal_analysis(
        self,
        task_id: str,
        *,
        platform: str,
        creator_id: str,
        limit: int,
        strategy: str,
        modalities: list[str],
        skip_existing: bool,
        generate_assets: bool,
    ) -> None:
        from creator_assistant.jobs.multimodal_analysis import run_multimodal_analysis

        database_url = self._database_url
        with session_scope(database_url) as session:
            progress = self._make_progress(session, task_id)
            _mark_running(session, task_id)
            summary = run_multimodal_analysis(
                session,
                platform=platform,
                creator_id=creator_id,
                limit=limit,
                strategy=strategy,
                modalities=modalities,
                skip_existing=skip_existing,
                generate_assets=generate_assets,
                progress=progress,
            )
            session.commit()

        self._record_success_multimodal(task_id, summary)

    def _run_cover_paradigm_analysis(
        self,
        task_id: str,
        *,
        scope: str,
        platforms: list[str],
        creator_ids: list[str],
        benchmark_group_ids: list[int],
        vertical: str | None,
        items_per_creator: int,
        template_count: int,
        include_metrics: bool,
        skip_existing: bool,
    ) -> None:
        from creator_assistant.jobs.cover_paradigm_analysis import run_cover_paradigm_analysis
        from creator_assistant.multimodal.adapters import MimoMultimodalClient

        database_url = self._database_url
        settings = Settings()
        client = MimoMultimodalClient(
            base_url=settings.multimodal_base_url,
            api_key=settings.multimodal_api_key or "",
            model=settings.multimodal_model,
        )
        with session_scope(database_url) as session:
            progress = self._make_progress(session, task_id)
            _mark_running(session, task_id)
            summary = run_cover_paradigm_analysis(
                session,
                scope=scope,
                platforms=platforms,
                creator_ids=creator_ids,
                benchmark_group_ids=benchmark_group_ids,
                vertical=vertical,
                items_per_creator=items_per_creator,
                template_count=template_count,
                include_metrics=include_metrics,
                skip_existing=skip_existing,
                client=client,
                progress=progress,
            )
            session.commit()

        self._record_success_cover_paradigm(task_id, summary)

    def _run_local_video_analysis(
        self,
        task_id: str,
        *,
        video_path: Path,
        original_filename: str,
        mime_type: str,
        file_size_bytes: int,
        base64_size_bytes: int,
        source_platform: str | None,
        title: str | None,
        source_note: str | None,
        tags: list[str],
        analysis_mode: str,
        fps: float,
        media_resolution: str,
        generate_assets: bool,
        retain_video: bool,
    ) -> None:
        from creator_assistant.jobs.local_video_analysis import run_local_video_analysis

        database_url = self._database_url
        with session_scope(database_url) as session:
            progress = self._make_progress(session, task_id)
            _mark_running(session, task_id)
            summary = run_local_video_analysis(
                database_url=database_url,
                video_path=video_path,
                original_filename=original_filename,
                mime_type=mime_type,
                file_size_bytes=file_size_bytes,
                base64_size_bytes=base64_size_bytes,
                source_platform=source_platform,
                title=title,
                source_note=source_note,
                tags=tags,
                analysis_mode=analysis_mode,
                fps=fps,
                media_resolution=media_resolution,
                generate_assets=generate_assets,
                retain_video=retain_video,
                progress=progress,
            )
            session.commit()

        # Local video analysis writes its own report artifact (markdown file).
        report_path = Path(summary["report_path"])
        self._record_success(task_id, summary, report_path)

    # ------------------------------------------------------------- outcomes

    def _record_success(self, task_id: str, summary: dict, report_path: Path) -> None:
        database_url = self._database_url
        with session_scope(database_url) as session:
            update_workbench_task(
                session,
                task_id,
                status="succeeded",
                stage=STAGE_COMPLETED,
                progress_message="任务已完成",
                result_payload=summary,
                artifacts={
                    "report_path": str(report_path),
                    "report_name": report_path.name,
                },
                warnings=list(summary.get("warnings") or []),
                finished_at=datetime.now(UTC),
            )
            append_workbench_task_event(
                session,
                task_id,
                level="success",
                stage=STAGE_COMPLETED,
                message=f"报告已写入：{report_path}",
                details=_task_event_details(
                    session,
                    task_id,
                    {"report_artifact": str(report_path)},
                ),
            )

    def _record_success_multimodal(self, task_id: str, summary: dict) -> None:
        """Multimodal analysis produces no report artifact — record the summary only."""
        database_url = self._database_url
        with session_scope(database_url) as session:
            update_workbench_task(
                session,
                task_id,
                status="succeeded",
                stage=STAGE_COMPLETED,
                progress_message="多模态分析已完成",
                result_payload=summary,
                finished_at=datetime.now(UTC),
            )
            append_workbench_task_event(
                session,
                task_id,
                level="success",
                stage=STAGE_COMPLETED,
                message=(
                    f"多模态分析完成：成功 {summary.get('created', 0)} · "
                    f"失败 {summary.get('failed', 0)} · "
                    f"跳过 {summary.get('skipped', 0)}"
                ),
                details=_task_event_details(session, task_id, dict(summary)),
            )

    def _record_success_cover_paradigm(self, task_id: str, summary: dict) -> None:
        """Cover paradigm analysis writes DB rows only — record a readable summary."""
        database_url = self._database_url
        with session_scope(database_url) as session:
            update_workbench_task(
                session,
                task_id,
                status="succeeded",
                stage=STAGE_COMPLETED,
                progress_message="封面范式分析已完成",
                result_payload=summary,
                finished_at=datetime.now(UTC),
            )
            append_workbench_task_event(
                session,
                task_id,
                level="success",
                stage=STAGE_COMPLETED,
                message=(
                    f"封面范式分析完成：分析 {summary.get('analyzed', 0)} · "
                    f"失败 {summary.get('failed', 0)} · "
                    f"跳过 {summary.get('skipped', 0)} · "
                    f"账号范式 {summary.get('account_paradigms', 0)} · "
                    f"垂类范式 {summary.get('vertical_paradigms', 0)}"
                ),
                details=_task_event_details(session, task_id, dict(summary)),
            )

    def _record_failure(self, task_id: str, exc: Exception) -> None:
        database_url = self._database_url
        error_code, error_message, error_payload = _map_error(exc)
        error_payload = dict(error_payload or {})
        error_payload.update(_provider_diagnostic(exc))

        with session_scope(database_url) as session:
            update_workbench_task(
                session,
                task_id,
                status="failed",
                stage=_failure_stage(error_code),
                progress_message=error_message,
                error_code=error_code,
                error_message=error_message,
                error_payload=error_payload,
                finished_at=datetime.now(UTC),
            )
            append_workbench_task_event(
                session,
                task_id,
                level="error",
                stage=_failure_stage(error_code),
                message=error_message,
                details=_task_event_details(
                    session,
                    task_id,
                    error_payload,
                ),
            )

    def _record_cancelled(self, task_id: str) -> None:
        with session_scope(self._database_url) as session:
            update_workbench_task(
                session, task_id, status="cancelled", progress_message="任务已取消", finished_at=datetime.now(UTC)
            )
            append_workbench_task_event(
                session,
                task_id,
                "info",
                STAGE_COMPLETED,
                "任务已安全取消",
                _task_event_details(session, task_id),
            )

    def _ensure_startup_recovery(self, *, task_id: str | None = None) -> None:
        """Hook kept for API compatibility; analytics tasks have no resumable state."""
        with self._lock:
            self._startup_recovery_checked = True

    def get_task(self, task_id: str) -> dict | None:
        self._ensure_startup_recovery(task_id=task_id)
        with session_scope(self._database_url) as session:
            fail_stale_running_tasks(session)
            task = _get_task(session, task_id)
            if task is None:
                return None
            return _serialize_with_events(session, task)

    def get_latest_task(self) -> dict | None:
        self._ensure_startup_recovery()
        with session_scope(self._database_url) as session:
            fail_stale_running_tasks(session)
            task = _get_latest_task(session)
            if task is None:
                return None
            return _serialize_with_events(session, task)

    def list_recent_tasks(self, limit: int = 20) -> list[dict]:
        from creator_assistant.db.workbench_repositories import list_recent_workbench_tasks
        from creator_assistant.workbench.serializers import serialize_workbench_task_brief

        self._ensure_startup_recovery()
        with session_scope(self._database_url) as session:
            fail_stale_running_tasks(session)
            return [serialize_workbench_task_brief(task) for task in list_recent_workbench_tasks(session, limit)]

    def get_task_events(
        self,
        task_id: str,
        after_event_id: int | None = None,
        *,
        limit: int | None = None,
    ) -> list[dict] | None:
        from creator_assistant.workbench.serializers import serialize_workbench_task_event

        self._ensure_startup_recovery(task_id=task_id)
        with session_scope(self._database_url) as session:
            fail_stale_running_tasks(session)
            if _get_task(session, task_id) is None:
                return None
            events = list_workbench_task_events(
                session,
                task_id,
                after_event_id=after_event_id,
                limit=limit or DEFAULT_WORKBENCH_EVENT_LIMIT,
            )
            return [serialize_workbench_task_event(event) for event in events]

    def wait_for_completion(self, task_id: str, timeout: float = 30.0) -> bool:
        """Test helper: block until the worker for ``task_id`` reaches a terminal state."""
        with self._lock:
            event = self._completion_events.get(task_id)
        if event is not None:
            return event.wait(timeout=timeout)
        return True


# ----------------------------------------------------------------- helpers


class TaskCancelledError(RuntimeError):
    """Raised at a cooperative task cancellation checkpoint."""


def _mark_running(session: Session, task_id: str) -> None:
    clear_workbench_task_error(session, task_id)
    update_workbench_task(
        session,
        task_id,
        status="running",
        started_at=datetime.now(UTC),
        bump_updated_at=True,
    )
    session.commit()


def _get_task(session: Session, task_id: str):
    from creator_assistant.db.workbench_repositories import get_workbench_task

    return get_workbench_task(session, task_id)


def _get_active_task(session: Session):
    from creator_assistant.db.workbench_repositories import get_active_workbench_task

    return get_active_workbench_task(session)


def _get_latest_task(session: Session):
    from creator_assistant.db.workbench_repositories import get_latest_workbench_task

    return get_latest_workbench_task(session)


def _serialize_with_events(session: Session, task) -> dict:
    from creator_assistant.workbench.serializers import serialize_workbench_task, serialize_workbench_task_event

    payload = serialize_workbench_task(task, session=session)
    events = list_workbench_task_events(
        session,
        task.task_id,
        limit=DEFAULT_WORKBENCH_EVENT_LIMIT,
    )
    payload["events"] = [serialize_workbench_task_event(event) for event in events]
    return payload


def _merge_workbench_event_details(*detail_sets: dict[str, Any] | None) -> dict[str, Any] | None:
    merged: dict[str, Any] = {}
    for detail_set in detail_sets:
        if not detail_set:
            continue
        for key, value in detail_set.items():
            if value is not None:
                merged[key] = value
    return merged or None


def _task_event_details(
    session: Session,
    task_id: str,
    details: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    return _merge_workbench_event_details(
        None,
        details,
    )


def _worker_supports_keyword(worker: Any, keyword: str) -> bool:
    try:
        parameters = inspect.signature(worker).parameters.values()
    except (TypeError, ValueError):
        return False
    return any(parameter.name == keyword or parameter.kind is inspect.Parameter.VAR_KEYWORD for parameter in parameters)


def _map_error(exc: Exception) -> tuple[str, str, dict]:
    """Map an exception to (error_code, chinese_message, diagnostic_payload)."""
    if isinstance(exc, LiveCollectError):
        message = str(exc)
        code = "live_collect_error"
        # Surface the cookie guidance in Chinese when applicable.
        if "cookie" in message.lower() or "登录" in message or "小红书号" in message:
            user_message = "当前未配置有效 cookie 或账号解析失败，请检查 .env 后重试，或改用主页链接 / 分享链接。"
        else:
            user_message = message
        return code, user_message, {"type": type(exc).__name__, "detail": message}

    if isinstance(exc, ValueError):
        return (
            "invalid_input",
            f"参数校验失败：{exc}",
            {"type": type(exc).__name__, "detail": str(exc)},
        )

    return (
        "internal_error",
        "任务执行过程中发生未预期的错误，请重试或查看诊断详情。",
        {
            "type": type(exc).__name__,
            "detail": str(exc),
            "traceback": traceback.format_exc(),
        },
    )


def _failure_stage(error_code: str) -> str:
    if error_code == "live_collect_error":
        return STAGE_COLLECTING
    if error_code == "invalid_input":
        return STAGE_VALIDATING
    return STAGE_ANALYZING


def _provider_diagnostic(exc: Exception) -> dict[str, Any]:
    """Build safe provider diagnostics without copying secrets or raw bodies."""
    raw_status = getattr(exc, "status_code", None) or getattr(exc, "http_status", None)
    if raw_status is None:
        match = re.search(r"\bHTTP\s+(\d{3})\b", str(exc), flags=re.IGNORECASE)
        raw_status = int(match.group(1)) if match else None
    provider = getattr(exc, "provider", None) or getattr(exc, "provider_name", None)
    model = getattr(exc, "model", None) or getattr(exc, "model_name", None)
    detail = str(exc)
    redacted = re.sub(
        r"(?i)(api[-_ ]?key|authorization|cookie|token)[=:][^,; ]+",
        r"\1=[REDACTED]",
        detail,
    )[:500]
    retryable = (
        bool(getattr(exc, "retryable", False))
        or isinstance(exc, (TimeoutError, ConnectionError))
        or raw_status in {408, 429, 500, 502, 503, 504}
    )
    payload: dict[str, Any] = {
        "provider": str(provider) if provider else None,
        "model": str(model) if model else None,
        "http_status": int(raw_status) if raw_status is not None else None,
        "retryable": retryable,
        "response_summary": redacted,
    }
    if payload["http_status"] in {400, 401, 403}:
        payload["remediation"] = "检查 provider、模型名称、权限和项目配置后重试。"
    elif payload["http_status"] in {408, 429, 500, 502, 503, 504} or retryable:
        payload["remediation"] = "上游或网络错误，可按任务节点重试。"
    else:
        payload["remediation"] = "检查输入、资产和本地媒体工具后重试。"
    return payload


def _merge_details(base: dict[str, Any] | None, extra: dict[str, Any] | None) -> dict[str, Any] | None:
    if not base and not extra:
        return None
    merged = dict(base or {})
    merged.update(extra or {})
    return merged


# Module-level singleton used by the API layer.
runner = WorkbenchTaskRunner()
