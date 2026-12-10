from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel

from creator_assistant.agents.orchestrator import Orchestrator
from creator_assistant.agents.paradigm.paradigm_orchestrator import analyze_creator_paradigms
from creator_assistant.api.pages import (
    render_content_decision_detail_page,
    render_content_item_detail_page,
    render_creator_detail_page,
    render_paradigm_view_page,
)
from creator_assistant.api.pages.accounts_page import render_accounts_page
from creator_assistant.api.pages.analysis_page import render_analysis_page
from creator_assistant.api.pages.decisions_page import render_decisions_page
from creator_assistant.api.pages.local_video_page import render_local_video_page
from creator_assistant.api.pages.model_settings_page import render_model_settings_page
from creator_assistant.api.pages.overview_page import render_overview_page
from creator_assistant.api.pages.reports_page import render_reports_page
from creator_assistant.api.pages.task_center_page import render_task_center_page
from creator_assistant.api.pages.video_assets_page import render_video_assets_page
from creator_assistant.config import Settings, get_default_benchmark_groups_path, get_default_reports_dir
from creator_assistant.db.repositories import (
    get_content_decision_run,
    get_content_item,
    get_cover_feature,
    get_creator,
    list_content_calendar_items,
    list_content_decision_runs,
    list_content_items,
    list_creator_paradigms,
    list_creators,
    list_job_runs,
    list_metric_snapshots,
    list_signal_events,
    list_topic_execution_briefs,
    list_topic_opportunities,
    load_paradigm_items,
)
from creator_assistant.db.session import session_scope
from creator_assistant.jobs.daily import main as run_daily_job
from creator_assistant.jobs.import_json import main as run_import_json
from creator_assistant.jobs.manual_collect import main as run_manual_collect
from creator_assistant.llm.client import chat_json
from creator_assistant.platforms.live_collect import LiveCollectError
from creator_assistant.storage.report_archive import read_report
from creator_assistant.storage.report_catalog import count_reports, delete_report, list_report_descriptors_page

router = APIRouter()


class DailyJobRequest(BaseModel):
    config_path: str | None = None
    report_dir: str | None = None
    platforms: list[str] | None = None
    benchmark_group_ids: list[int] | None = None


class JsonImportRequest(BaseModel):
    import_path: str
    report_dir: str | None = None


class ManualCollectRequest(BaseModel):
    platform: str
    creator_ids: list[str]
    report_dir: str | None = None


class ParadigmAnalyzeRequest(BaseModel):
    platform: str
    creator_id: str
    nickname: str | None = None
    run_cover: bool = True
    run_title: bool = True
    limit: int = 500


def _serialize_job_run(row) -> dict:
    return {
        "id": row.id,
        "job_name": row.job_name,
        "job_type": row.job_type,
        "status": row.status,
        "started_at": row.started_at.isoformat(),
        "finished_at": row.finished_at.isoformat() if row.finished_at else None,
        "details": row.details,
    }


def _serialize_signal_event(row) -> dict:
    return {
        "id": row.id,
        "signal_type": row.signal_type,
        "platform": row.platform,
        "entity_id": row.entity_id,
        "score": row.score,
        "reason": row.reason,
        "detected_at": row.detected_at.isoformat() if row.detected_at else None,
        "status": row.status,
    }


def _serialize_creator(row) -> dict:
    return {
        "id": row.id,
        "platform": row.platform,
        "creator_id": row.creator_id,
        "nickname": row.nickname,
        "profile_url": row.profile_url,
        "bio": row.bio,
    }


def _serialize_content_item(row, latest_metrics: dict | None = None) -> dict:
    item = {
        "id": row.id,
        "platform": row.platform,
        "content_id": row.content_id,
        "creator_id": row.creator_id,
        "title": row.title,
        "caption": row.caption,
        "video_details": row.video_details if isinstance(row.video_details, dict) else None,
    }
    if latest_metrics is not None:
        item["latest_metrics"] = latest_metrics
    return item


def _serialize_cover_feature(row) -> dict:
    return {
        "content_id": row.content_id,
        "aspect_ratio": row.aspect_ratio,
        "dominant_color": row.dominant_color,
        "brightness": row.brightness,
        "saturation": row.saturation,
        "text_density": row.text_density,
        "has_face": row.has_face,
        "face_count": row.face_count,
        "ocr_text": row.ocr_text,
        "analyzed_at": row.analyzed_at.isoformat() if row.analyzed_at else None,
    }


def _serialize_report_path(path: Path) -> dict:
    return {
        "name": path.name,
        "path": str(path),
        "updated_at": path.stat().st_mtime,
    }


def _serialize_content_decision_run_summary(row) -> dict:
    return {
        "run_id": row.run_id,
        "account_name": row.account_name,
        "vertical": row.vertical,
        "platforms": list(row.platforms or []),
        "generated_at": row.generated_at.isoformat() if row.generated_at else None,
        "report_name": Path(row.report_path).name if row.report_path else None,
        "report_path": row.report_path,
        "enhanced": bool((row.brief or {}).get("enhance")),
    }


def _serialize_content_decision_run_detail(row, opportunities, calendar, briefs) -> dict:
    summary = _serialize_content_decision_run_summary(row)
    brief = dict(row.brief or {})
    outputs = dict(brief.pop("_outputs", {}) or {})
    summary.update(
        {
            "brief": brief,
            "opportunities": [opp.data for opp in opportunities],
            "calendar": [item.data for item in calendar],
            "execution_briefs": [brief.data for brief in briefs],
            "cover_recommendations": outputs.get("cover_recommendations", []),
            "cover_production_plans": outputs.get("cover_production_plans", []),
        }
    )
    return summary


def _build_dashboard_payload(
    platform: str | None = None,
    *,
    report_limit: int = 5,
    report_offset: int = 0,
) -> dict:
    settings = Settings()
    report_dir = get_default_reports_dir()
    with session_scope(settings.database_url) as session:
        job_runs = list_job_runs(session, limit=5, offset=0)
        signal_events = list_signal_events(session, platform=platform, limit=10, offset=0)
        creators = list_creators(session, platform=platform, limit=10, offset=0)
        content_items = list_content_items(session, platform=platform, limit=10, offset=0)
        serialized_job_runs = [_serialize_job_run(row) for row in job_runs]
        serialized_signal_events = [_serialize_signal_event(row) for row in signal_events]
        serialized_creators = [_serialize_creator(row) for row in creators]
        serialized_content_items = [_serialize_content_item(row) for row in content_items]

    safe_report_limit = max(1, min(int(report_limit), 100))
    safe_report_offset = max(0, int(report_offset))
    reports = list_report_descriptors_page(report_dir, limit=safe_report_limit, offset=safe_report_offset)
    reports_total = count_reports(report_dir)
    latest_report = reports[0] if reports else None

    return {
        "platform": platform,
        "default_report_dir": str(report_dir),
        "summary": {
            "job_runs_count": len(serialized_job_runs),
            "signal_events_count": len(serialized_signal_events),
            "creators_count": len(serialized_creators),
            "content_items_count": len(serialized_content_items),
            "reports_count": reports_total,
        },
        "reports_pagination": {
            "total": reports_total,
            "limit": safe_report_limit,
            "offset": safe_report_offset,
            "has_next": safe_report_offset + safe_report_limit < reports_total,
            "has_prev": safe_report_offset > 0,
        },
        "latest_job_run": serialized_job_runs[0] if serialized_job_runs else None,
        "latest_report": latest_report.to_dict() if latest_report else None,
        "job_runs": serialized_job_runs,
        "signal_events": serialized_signal_events,
        "creators": serialized_creators,
        "content_items": serialized_content_items,
        "reports": [report.to_dict() for report in reports],
    }


@router.get("/health", summary="健康检查", description="确认 API 服务已经成功启动。")
def health() -> dict:
    return {"status": "ok"}


@router.get(
    "/",
    response_class=HTMLResponse,
    summary="首页看板",
    description="返回可视化首页，展示最近任务、信号、报告和操作表单。",
)
def homepage(platform: str | None = None) -> HTMLResponse:
    payload = _build_dashboard_payload(platform=platform)
    return HTMLResponse(render_overview_page(payload))


@router.post(
    "/preview/fixtures",
    summary="预览 fixture 数据",
    description="对传入的 fixture 负载执行解析与归一化，但不依赖 benchmark 配置。",
)
def preview_fixtures(payloads_by_platform: dict[str, list[dict]]) -> dict:
    orchestrator = Orchestrator()
    return orchestrator.run_fixture_preview(payloads_by_platform)


@router.post("/preview/config", summary="按配置预览", description="读取 benchmark 示例配置，执行配置驱动的预览流程。")
def preview_config() -> dict:
    orchestrator = Orchestrator()
    return orchestrator.run_config_preview(get_default_benchmark_groups_path())


@router.post(
    "/jobs/daily", summary="执行每日任务", description="运行 benchmark 驱动的 daily job，持久化结果并导出报告。"
)
def trigger_daily_job(request: DailyJobRequest) -> dict:
    return run_daily_job(
        config_path=Path(request.config_path) if request.config_path else None,
        platforms=request.platforms,
        benchmark_group_ids=request.benchmark_group_ids,
        report_dir=Path(request.report_dir) if request.report_dir else None,
    )


@router.post(
    "/imports/json", summary="导入外部 JSON", description="从本地 JSON 路径导入数据并送进归一化、信号和报告流程。"
)
def import_json_payloads(request: JsonImportRequest) -> dict:
    try:
        return run_import_json(
            import_path=Path(request.import_path),
            report_dir=Path(request.report_dir) if request.report_dir else None,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/imports/json/upload",
    summary="上传 JSON 文件导入",
    description="通过 multipart 上传 .json 文件并送进归一化、信号和报告流程（前端文件上传用）。",
)
async def upload_import_json(
    file: UploadFile = File(...),
    report_dir: str | None = Form(None),
) -> dict:
    import json
    import os
    import tempfile

    if not file.filename or not file.filename.lower().endswith(".json"):
        raise HTTPException(status_code=400, detail="请上传 .json 文件。")
    raw = await file.read()
    if len(raw) > 50 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="文件过大，请拆分后上传（上限 50MB）。")
    try:
        json.loads(raw.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise HTTPException(status_code=400, detail=f"JSON 解析失败：{exc}") from exc

    # Reuse the existing import path by writing a temp file then calling run_import_json.
    # Refactoring load_payloads_by_platform to accept a parsed dict is a later cleanup.
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tmp:
        tmp.write(raw)
        tmp_path = Path(tmp.name)
    try:
        return run_import_json(
            import_path=tmp_path,
            report_dir=Path(report_dir) if report_dir else None,
            source_name=Path(file.filename).stem,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        os.unlink(tmp_path)


@router.post(
    "/collect/creators",
    summary="手动采集账号",
    description="手动选择平台并填写账号标识，执行真实采集、入库和报告导出。",
)
def collect_creators(request: ManualCollectRequest) -> dict:
    try:
        return run_manual_collect(
            platform=request.platform,
            creator_ids=request.creator_ids,
            report_dir=Path(request.report_dir) if request.report_dir else None,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except LiveCollectError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get("/job-runs", summary="查询任务运行记录", description="返回最近的 job run 列表，支持分页。")
def get_job_runs(limit: int = 20, offset: int = 0) -> dict:
    settings = Settings()
    with session_scope(settings.database_url) as session:
        rows = list_job_runs(session, limit=limit, offset=offset)
        return {
            "limit": limit,
            "offset": offset,
            "job_runs": [_serialize_job_run(row) for row in rows],
        }


@router.get("/signal-events", summary="查询信号事件", description="返回最近生成的信号事件，支持平台过滤和分页。")
def get_signal_events(
    platform: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> dict:
    settings = Settings()
    with session_scope(settings.database_url) as session:
        rows = list_signal_events(session, platform=platform, limit=limit, offset=offset)
        return {
            "limit": limit,
            "offset": offset,
            "signal_events": [_serialize_signal_event(row) for row in rows],
        }


@router.get("/creators", summary="查询创作者", description="返回已持久化的创作者列表，支持平台过滤和分页。")
def get_creators(
    platform: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> dict:
    settings = Settings()
    with session_scope(settings.database_url) as session:
        rows = list_creators(session, platform=platform, limit=limit, offset=offset)
        return {
            "limit": limit,
            "offset": offset,
            "creators": [_serialize_creator(row) for row in rows],
        }


@router.get(
    "/content-items", summary="查询内容条目", description="返回已持久化的内容条目，支持平台、创作者和分页过滤。"
)
def get_content_items(
    platform: str | None = None,
    creator_id: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> dict:
    settings = Settings()
    with session_scope(settings.database_url) as session:
        rows = list_content_items(
            session,
            platform=platform,
            creator_id=creator_id,
            limit=limit,
            offset=offset,
        )
        return {
            "limit": limit,
            "offset": offset,
            "content_items": [_serialize_content_item(row) for row in rows],
        }


@router.get(
    "/creators/{platform}/{creator_id}",
    summary="查询创作者详情",
    description="返回单个创作者 + 最近内容条目（含最新指标）+ 最新范式记录。",
)
def get_creator_detail(platform: str, creator_id: str) -> dict:
    settings = Settings()
    with session_scope(settings.database_url) as session:
        creator = get_creator(session, platform, creator_id)
        if creator is None:
            raise HTTPException(status_code=404, detail="创作者不存在。")
        content_rows = list_content_items(session, platform=platform, creator_id=creator_id, limit=20, offset=0)
        # Attach latest metrics per content item so the page can render bars without a
        # second round-trip. Reads the latest MetricSnapshot per content_id.
        content_items: list[dict] = []
        for row in content_rows:
            snaps = list_metric_snapshots(session, row.content_id, entity_type="content", limit=1)
            latest = snaps[-1] if snaps else None
            metrics = None
            if latest is not None:
                metrics = {
                    "view_count": latest.view_count,
                    "like_count": latest.like_count,
                    "comment_count": latest.comment_count,
                    "share_count": latest.share_count,
                    "favorite_count": latest.favorite_count,
                    "snapshot_time": latest.snapshot_time.isoformat() if latest.snapshot_time else None,
                }
            content_items.append(_serialize_content_item(row, latest_metrics=metrics))
        paradigms = list_creator_paradigms(session, creator_id=creator_id, platform=platform, limit=10)
        return {
            "creator": _serialize_creator(creator),
            "content_items": content_items,
            "paradigms": [
                {
                    "id": p.id,
                    "paradigm_type": p.paradigm_type,
                    "paradigm_data": p.paradigm_data,
                    "generated_at": p.generated_at.isoformat() if p.generated_at else None,
                }
                for p in paradigms
            ],
        }


@router.get(
    "/content-items/{platform}/{content_id}",
    summary="查询内容条目详情",
    description="返回单个内容条目 + 互动指标时间序列（趋势图用）+ 封面特征（若有）。",
)
def get_content_item_detail(platform: str, content_id: str) -> dict:
    settings = Settings()
    with session_scope(settings.database_url) as session:
        item = get_content_item(session, platform, content_id)
        if item is None:
            raise HTTPException(status_code=404, detail="内容条目不存在。")
        snapshots = list_metric_snapshots(session, content_id, entity_type="content", limit=100)
        cover = get_cover_feature(session, content_id)
        return {
            "content_item": _serialize_content_item(item),
            "cover_feature": _serialize_cover_feature(cover) if cover else None,
            "metric_snapshots": [
                {
                    "snapshot_time": s.snapshot_time.isoformat() if s.snapshot_time else None,
                    "view_count": s.view_count,
                    "like_count": s.like_count,
                    "comment_count": s.comment_count,
                    "share_count": s.share_count,
                    "favorite_count": s.favorite_count,
                }
                for s in snapshots
            ],
        }


@router.get("/reports/recent", summary="查询最近报告", description="列出最近导出的报告文件。")
def get_recent_reports(limit: int = 20, offset: int = 0) -> dict:
    report_dir = get_default_reports_dir()
    safe_limit = max(1, min(int(limit), 100))
    safe_offset = max(0, int(offset))
    rows = list_report_descriptors_page(report_dir, limit=safe_limit, offset=safe_offset)
    total = count_reports(report_dir)
    return {
        "report_dir": str(report_dir),
        "reports": [row.to_dict() for row in rows],
        "total": total,
        "limit": safe_limit,
        "offset": safe_offset,
        "has_next": safe_offset + safe_limit < total,
        "has_prev": safe_offset > 0,
    }


@router.get(
    "/reports/view",
    response_class=HTMLResponse,
    summary="报告中心页",
    description="服务端渲染的报告中心 HTML（报告列表 + 下载链接）。",
)
def reports_view(limit: int = 10, offset: int = 0) -> HTMLResponse:
    payload = _build_dashboard_payload(report_limit=limit, report_offset=offset)
    return HTMLResponse(render_reports_page(payload))


@router.get("/reports/{report_name}", summary="读取单个报告", description="按文件名读取某一份已导出的报告内容。")
def get_report(report_name: str) -> dict:
    try:
        report_path, body = read_report(get_default_reports_dir(), report_name)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Report not found.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        "name": report_path.name,
        "path": str(report_path),
        "body": body,
    }


@router.get(
    "/reports/{report_name}/download",
    summary="下载报告文件",
    description="以附件形式下载报告 markdown 文件（Content-Disposition: attachment）。",
)
def download_report(report_name: str):
    try:
        report_path, body = read_report(get_default_reports_dir(), report_name)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Report not found.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    encoded_name = quote(report_path.name)
    headers = {"Content-Disposition": f"attachment; filename*=UTF-8''{encoded_name}"}
    return PlainTextResponse(
        body,
        media_type="text/markdown; charset=utf-8",
        headers=headers,
    )


@router.delete("/reports/{report_name}", summary="删除报告", description="物理删除默认报告目录中的 Markdown 报告。")
def delete_report_file(report_name: str) -> dict:
    try:
        deleted = delete_report(get_default_reports_dir(), report_name)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="报告不存在。") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"deleted": True, "name": deleted.name}


@router.get("/dashboard", summary="查询聚合看板数据", description="返回最近任务、信号、创作者、内容和报告的聚合 JSON。")
def get_dashboard(platform: str | None = None) -> dict:
    return _build_dashboard_payload(platform=platform)


@router.get(
    "/content-decisions/view",
    response_class=HTMLResponse,
    summary="内容决策列表页",
    description="服务端渲染的内容决策工作台 HTML（Brief 表单 + 最近决策）。",
)
def content_decision_list_page() -> HTMLResponse:
    payload = _build_dashboard_payload()
    return HTMLResponse(render_decisions_page(payload))


@router.get("/content-decisions", summary="查询内容决策记录", description="返回最近的新账号内容决策 run 列表。")
def list_content_decisions(
    account_name: str | None = None,
    vertical: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> dict:
    settings = Settings()
    with session_scope(settings.database_url) as session:
        runs = list_content_decision_runs(
            session,
            account_name=account_name,
            vertical=vertical,
            limit=limit,
            offset=offset,
        )
        return {
            "limit": limit,
            "offset": offset,
            "runs": [_serialize_content_decision_run_summary(row) for row in runs],
        }


@router.get(
    "/content-decisions/{run_id}",
    summary="查询单个内容决策详情",
    description="返回一个 run 的选题池/日历/执行卡全量结构化数据。",
)
def get_content_decision_detail(run_id: str) -> dict:
    settings = Settings()
    with session_scope(settings.database_url) as session:
        run = get_content_decision_run(session, run_id)
        if run is None:
            raise HTTPException(status_code=404, detail="内容决策记录不存在。")
        opportunities = list_topic_opportunities(session, run_id)
        calendar = list_content_calendar_items(session, run_id)
        briefs = list_topic_execution_briefs(session, run_id)
        return _serialize_content_decision_run_detail(run, opportunities, calendar, briefs)


@router.get(
    "/content-decisions/{run_id}/report",
    summary="查询内容决策报告正文",
    description="返回一个 run 对应的 markdown 报告正文。",
)
def get_content_decision_report(run_id: str) -> dict:
    settings = Settings()
    with session_scope(settings.database_url) as session:
        run = get_content_decision_run(session, run_id)
        if run is None:
            raise HTTPException(status_code=404, detail="内容决策记录不存在。")
        if not run.report_path:
            raise HTTPException(status_code=404, detail="该记录未关联报告文件。")
        report_name = Path(run.report_path).name
        try:
            report_path, body = read_report(Path(run.report_path).parent, report_name)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail="报告文件不存在。") from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {
            "run_id": run_id,
            "name": report_path.name,
            "path": str(report_path),
            "body": body,
        }


@router.post(
    "/paradigms/analyze", summary="运行范式分析", description="对指定创作者运行 hook/cover/title 范式分析并持久化结果。"
)
def analyze_paradigms(request: ParadigmAnalyzeRequest) -> dict:
    settings = Settings()
    try:
        with session_scope(settings.database_url) as session:
            # Resolve nickname from DB if not supplied
            nickname = request.nickname
            if not nickname:
                creators = list_creators(session, platform=request.platform, limit=500)
                match = next((c for c in creators if c.creator_id == request.creator_id), None)
                nickname = match.nickname if match else "(unknown)"

            rows = load_paradigm_items(
                session,
                platform=request.platform,
                creator_id=request.creator_id,
                limit=request.limit,
            )
            items = rows

            results = analyze_creator_paradigms(
                session,
                platform=request.platform,
                creator_id=request.creator_id,
                nickname=nickname,
                items=items,
                run_cover=request.run_cover,
                run_title=request.run_title,
                chat_fn=chat_json,
            )
            results["loaded_content_count"] = len(items)
            return results
    except Exception as exc:  # noqa: BLE001 — surface LLM/cover errors as 400, not 500 stacks
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/paradigms", summary="查询范式分析结果", description="返回已持久化的创作者范式分析结果。")
def get_paradigms(
    creator_id: str | None = None,
    paradigm_type: str | None = None,
    platform: str | None = None,
    limit: int = 20,
) -> dict:
    settings = Settings()
    with session_scope(settings.database_url) as session:
        rows = list_creator_paradigms(
            session,
            creator_id=creator_id,
            paradigm_type=paradigm_type,
            platform=platform,
            limit=limit,
        )
        return {
            "limit": limit,
            "paradigms": [
                {
                    "id": row.id,
                    "creator_id": row.creator_id,
                    "platform": row.platform,
                    "paradigm_type": row.paradigm_type,
                    "paradigm_data": row.paradigm_data,
                    "generated_at": row.generated_at.isoformat() if row.generated_at else None,
                }
                for row in rows
            ],
        }


# ----------------------------------------------------------------- detail HTML pages (P1)


@router.get(
    "/accounts/view",
    response_class=HTMLResponse,
    summary="账号与内容页",
    description="服务端渲染的账号库与内容库 HTML（含手动采集 + JSON 导入表单）。",
)
def accounts_view(platform: str | None = None) -> HTMLResponse:
    payload = _build_dashboard_payload(platform=platform)
    return HTMLResponse(render_accounts_page(payload))


@router.get(
    "/analysis/view",
    response_class=HTMLResponse,
    summary="分析工作台页",
    description="服务端渲染的分析工作台 HTML（含范式分析 + 多模态拆解表单）。",
)
def analysis_view(platform: str | None = None) -> HTMLResponse:
    payload = _build_dashboard_payload(platform=platform)
    return HTMLResponse(render_analysis_page(payload))


@router.get(
    "/video-assets/view",
    response_class=HTMLResponse,
    summary="视频资产包页",
    description="服务端渲染的视频资产包 HTML（分镜时间轴 + 可复制 Prompt）。",
)
def video_assets_view() -> HTMLResponse:
    payload = _build_dashboard_payload()
    return HTMLResponse(render_video_assets_page(payload))


@router.get(
    "/local-video/view",
    response_class=HTMLResponse,
    summary="本地视频拆解页",
    description="服务端渲染的本地视频拆解 HTML（上传表单 + 历史记录）。",
)
def local_video_view() -> HTMLResponse:
    payload = _build_dashboard_payload()
    return HTMLResponse(render_local_video_page(payload))


@router.get(
    "/settings/models/view",
    response_class=HTMLResponse,
    summary="模型设置页",
    description="服务端渲染的模型设置 HTML（文本模型 + 多模态模型，API Key 不回显）。",
)
def model_settings_view() -> HTMLResponse:
    payload = _build_dashboard_payload()
    return HTMLResponse(render_model_settings_page(payload))


@router.get(
    "/tasks/view",
    response_class=HTMLResponse,
    summary="任务中心页",
    description="服务端渲染的任务中心 HTML（每日对标任务表单 + 完整观测层）。",
)
def tasks_view() -> HTMLResponse:
    payload = _build_dashboard_payload()
    return HTMLResponse(render_task_center_page(payload))


@router.get(
    "/creators/{platform}/{creator_id}/view",
    response_class=HTMLResponse,
    summary="创作者详情页",
    description="服务端渲染的创作者详情 HTML（含钩子范式图、高赞内容图、内容表）。",
)
def creator_detail_page(platform: str, creator_id: str) -> HTMLResponse:
    return HTMLResponse(render_creator_detail_page(platform, creator_id))


@router.get(
    "/content-items/{platform}/{content_id}/view",
    response_class=HTMLResponse,
    summary="内容条目详情页",
    description="服务端渲染的内容条目详情 HTML（含互动趋势图、封面特征）。",
)
def content_item_detail_page(platform: str, content_id: str) -> HTMLResponse:
    return HTMLResponse(render_content_item_detail_page(platform, content_id))


@router.get(
    "/content-decisions/{run_id}/view",
    response_class=HTMLResponse,
    summary="内容决策详情页",
    description="服务端渲染的内容决策详情 HTML（选题/日历/执行卡 + 下载按钮）。",
)
def content_decision_detail_page(run_id: str) -> HTMLResponse:
    return HTMLResponse(render_content_decision_detail_page(run_id))


@router.get(
    "/paradigms/view",
    response_class=HTMLResponse,
    summary="范式查看页",
    description="服务端渲染的范式查看器 HTML（选择器 + 分析按钮 + 结果渲染）。",
)
def paradigm_view_page(
    creator_id: str | None = None,
    platform: str | None = None,
    paradigm_type: str | None = None,
) -> HTMLResponse:
    return HTMLResponse(
        render_paradigm_view_page(
            creator_id=creator_id,
            platform=platform,
            paradigm_type=paradigm_type,
        )
    )
