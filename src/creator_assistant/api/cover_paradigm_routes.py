from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse

from creator_assistant.api.pages.cover_paradigms_page import render_cover_paradigms_page
from creator_assistant.config import Settings
from creator_assistant.db.models import CreatorParadigm
from creator_assistant.db.session import session_scope

router = APIRouter(tags=["cover-paradigms"])

_COVER_TYPES = {"cover_multimodal", "cover_vertical"}


@router.get("/cover-paradigms", summary="列出封面范式")
def list_cover_paradigms(
    scope: Literal["account", "vertical"] = "account",
    platform: str | None = None,
    creator_id: str | None = None,
    vertical: str | None = None,
) -> dict:
    paradigm_type = "cover_vertical" if scope == "vertical" else "cover_multimodal"
    with session_scope(Settings().database_url) as session:
        query = session.query(CreatorParadigm).filter_by(paradigm_type=paradigm_type)
        if platform:
            query = query.filter_by(platform=platform)
        if creator_id:
            query = query.filter_by(creator_id=creator_id)
        if vertical:
            query = query.filter(CreatorParadigm.paradigm_data["vertical"].as_string() == vertical)
        rows = query.order_by(CreatorParadigm.generated_at.desc(), CreatorParadigm.id.desc()).limit(50).all()
        return {"paradigms": [_serialize(row) for row in rows]}


@router.get(
    "/cover-paradigms/view",
    response_class=HTMLResponse,
    summary="多模态封面范式页",
)
def cover_paradigms_view() -> HTMLResponse:
    with session_scope(Settings().database_url) as session:
        rows = (
            session.query(CreatorParadigm)
            .filter(CreatorParadigm.paradigm_type.in_(_COVER_TYPES))
            .order_by(CreatorParadigm.generated_at.desc(), CreatorParadigm.id.desc())
            .limit(20)
            .all()
        )
        payload = {"paradigms": [_serialize(row, detail=True) for row in rows]}
    return HTMLResponse(render_cover_paradigms_page(payload))


@router.get("/cover-paradigms/{paradigm_id}", summary="查看封面范式详情")
def get_cover_paradigm(paradigm_id: int) -> dict:
    with session_scope(Settings().database_url) as session:
        row = session.get(CreatorParadigm, paradigm_id)
        if row is None or row.paradigm_type not in _COVER_TYPES:
            raise HTTPException(status_code=404, detail="封面范式不存在。")
        return _serialize(row, detail=True)


def _serialize(row: CreatorParadigm, *, detail: bool = False) -> dict:
    data = row.paradigm_data or {}
    payload = {
        "id": row.id,
        "platform": row.platform,
        "creator_id": row.creator_id,
        "paradigm_type": row.paradigm_type,
        "generated_at": row.generated_at.isoformat() if row.generated_at else None,
    }
    if detail:
        payload["paradigm_data"] = data
    else:
        depth = data.get("analysis_depth") or {}
        payload["scope"] = data.get("scope")
        payload["template_count"] = len(data.get("template_library") or [])
        payload["analyzed_items"] = int(depth.get("analyzed_items") or 0)
        payload["failed_items"] = int(depth.get("failed_items") or 0)
    return payload
