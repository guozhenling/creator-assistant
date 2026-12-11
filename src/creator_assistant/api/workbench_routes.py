"""Workbench task observation API.

New homepage-facing endpoints for submitting and observing operator tasks.
The legacy `/jobs/daily` and `/collect/creators` endpoints remain for CLI,
scripts, and tests (spec §21.1); the homepage uses these workbench endpoints
exclusively (spec §21.2).
"""

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field, field_validator, model_validator

from creator_assistant.content_decision.schemas import NewAccountBrief
from creator_assistant.workbench.runner import runner

router = APIRouter(prefix="/workbench", tags=["workbench"])


SUPPORTED_PLATFORMS = ("douyin", "xiaohongshu", "youtube")


class DailyJobRequest(BaseModel):
    platforms: list[str] | None = None
    benchmark_group_ids: list[int] | None = None
    report_dir: str | None = None
    config_path: str | None = None


class ManualCollectRequest(BaseModel):
    platform: str
    creator_ids: list[str]
    report_dir: str | None = None

    @field_validator("platform")
    @classmethod
    def _validate_platform(cls, value: str) -> str:
        if value not in SUPPORTED_PLATFORMS:
            raise ValueError(f"不支持的平台：{value}，请选择 douyin、xiaohongshu 或 youtube。")
        return value

    @field_validator("creator_ids")
    @classmethod
    def _validate_creator_ids(cls, value: list[str]) -> list[str]:
        cleaned = [item.strip() for item in value if item and item.strip()]
        if not cleaned:
            raise ValueError("账号标识不能为空，请至少填写一个。")
        return cleaned


@router.post("/tasks/daily-job", summary="提交每日对标任务")
def submit_daily_job(request: DailyJobRequest) -> dict:
    from pathlib import Path

    task = runner.submit_daily_job(
        platforms=request.platforms,
        benchmark_group_ids=request.benchmark_group_ids,
        report_dir=Path(request.report_dir) if request.report_dir else None,
        config_path=Path(request.config_path) if request.config_path else None,
    )
    return task


@router.post("/tasks/manual-collect", summary="提交手动采集任务")
def submit_manual_collect(request: ManualCollectRequest) -> dict:
    from pathlib import Path

    try:
        task = runner.submit_manual_collect(
            platform=request.platform,
            creator_ids=request.creator_ids,
            report_dir=Path(request.report_dir) if request.report_dir else None,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return task


@router.post("/tasks/content-decision", summary="提交新账号内容决策任务")
def submit_content_decision(request: NewAccountBrief) -> dict:
    """Queue a new-account content decision task.

    ``NewAccountBrief`` is the Pydantic request model directly — its platform
    validator rejects unsupported platforms and dedups inputs. The optional
    ``enhance`` field (default False) toggles the LLM copy-polish layer.
    """
    try:
        brief = NewAccountBrief(**request.model_dump())
        task = runner.submit_content_decision(brief=brief, enhance=bool(request.enhance))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return task


class MultimodalAnalysisRequest(BaseModel):
    """Submit a multimodal analysis task for one creator's imported content."""

    platform: str
    creator_id: str
    limit: int = Field(default=20, ge=1, le=100)
    strategy: str = "standard"
    modalities: list[str] = Field(default_factory=lambda: ["image", "video", "audio"])
    skip_existing: bool = True
    generate_assets: bool = True

    @field_validator("platform")
    @classmethod
    def _validate_platform(cls, value: str) -> str:
        if value not in SUPPORTED_PLATFORMS:
            raise ValueError(f"不支持的平台：{value}，请选择 douyin、xiaohongshu 或 youtube。")
        return value

    @field_validator("creator_id")
    @classmethod
    def _validate_creator_id(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("请选择一个已采集账号。")
        return cleaned

    @field_validator("modalities")
    @classmethod
    def _validate_modalities(cls, value: list[str]) -> list[str]:
        allowed = {"text", "image", "video", "audio"}
        cleaned = [m.strip() for m in value if m and m.strip()]
        bad = [m for m in cleaned if m not in allowed]
        if bad:
            raise ValueError(f"不支持的模态：{bad}，请选择 text/image/video/audio。")
        if not cleaned:
            raise ValueError("请至少选择一个模态。")
        return cleaned


@router.post("/tasks/multimodal-analysis", summary="提交多模态分析任务")
def submit_multimodal_analysis(request: MultimodalAnalysisRequest) -> dict:
    """Queue a multimodal analysis task for one creator.

    Runs against already-imported content; the real provider adapter is a stub
    until the mimo-v2.5 request shape is confirmed, so this will record a failed
    task if no fake client is injected (never a fake-success result).
    """
    task = runner.submit_multimodal_analysis(
        platform=request.platform,
        creator_id=request.creator_id,
        limit=request.limit,
        strategy=request.strategy,
        modalities=request.modalities,
        skip_existing=request.skip_existing,
        generate_assets=request.generate_assets,
    )
    return task


class CoverParadigmAnalysisRequest(BaseModel):
    """Submit cover paradigm analysis across accounts or a vertical."""

    scope: str = "account"
    platforms: list[str]
    creator_ids: list[str] = Field(default_factory=list)
    benchmark_group_ids: list[int] = Field(default_factory=list)
    vertical: str | None = None
    items_per_creator: int = Field(default=20)
    template_count: int = Field(default=5, ge=1, le=10)
    include_metrics: bool = True
    skip_existing: bool = True

    @field_validator("scope")
    @classmethod
    def _validate_scope(cls, value: str) -> str:
        if value not in {"account", "vertical"}:
            raise ValueError("scope 必须是 account 或 vertical。")
        return value

    @field_validator("platforms")
    @classmethod
    def _validate_platforms(cls, value: list[str]) -> list[str]:
        cleaned = [item.strip() for item in value if item and item.strip()]
        bad = [item for item in cleaned if item not in SUPPORTED_PLATFORMS]
        if bad:
            raise ValueError(f"不支持的平台：{bad}")
        if not cleaned:
            raise ValueError("请至少选择一个平台。")
        return cleaned

    @field_validator("creator_ids")
    @classmethod
    def _validate_creator_ids(cls, value: list[str]) -> list[str]:
        return [item.strip() for item in value if item and item.strip()]

    @field_validator("items_per_creator")
    @classmethod
    def _validate_items_per_creator(cls, value: int) -> int:
        if value not in {10, 20, 50}:
            raise ValueError("items_per_creator 必须是 10、20 或 50。")
        return value

    @model_validator(mode="after")
    def _validate_scope_requirements(self) -> "CoverParadigmAnalysisRequest":
        if self.scope == "vertical":
            self.vertical = (self.vertical or "").strip()
            if not self.vertical:
                raise ValueError("垂类封面范式分析必须填写 vertical。")
        elif self.vertical is not None:
            self.vertical = self.vertical.strip() or None
        return self


@router.post("/tasks/cover-paradigm-analysis", summary="提交封面范式分析任务")
def submit_cover_paradigm_analysis(request: CoverParadigmAnalysisRequest) -> dict:
    return runner.submit_cover_paradigm_analysis(**request.model_dump())


@router.get("/tasks", summary="列出最近任务")
def list_recent_tasks(limit: int = Query(default=20, ge=1, le=100)) -> dict:
    return {"tasks": runner.list_recent_tasks(limit=limit)}


@router.get("/tasks/latest", summary="查询最近任务")
def get_latest_task() -> dict:
    task = runner.get_latest_task()
    if task is None:
        return {"task": None}
    return {"task": task}


@router.get("/tasks/{task_id}", summary="查询任务详情")
def get_task(task_id: str) -> dict:
    task = runner.get_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在。")
    return task


@router.get("/tasks/{task_id}/events", summary="查询任务事件流")
def get_task_events(task_id: str, after_event_id: int | None = None) -> dict:
    events = runner.get_task_events(task_id, after_event_id=after_event_id)
    if events is None:
        raise HTTPException(status_code=404, detail="任务不存在。")
    return {"task_id": task_id, "events": events}
