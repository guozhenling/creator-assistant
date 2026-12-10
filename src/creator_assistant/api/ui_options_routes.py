from fastapi import APIRouter

from creator_assistant.api.ui.options import list_account_options, list_benchmark_group_options
from creator_assistant.config import Settings
from creator_assistant.db.session import session_scope

router = APIRouter(prefix="/ui/options", tags=["ui-options"])


@router.get("/accounts", summary="账号选择项", description="返回已采集账号的中文展示选项。")
def account_options(platform: str | None = None, q: str | None = None, limit: int = 50) -> dict:
    with session_scope(Settings().database_url) as session:
        accounts = list_account_options(session, platform=platform, q=q, limit=max(1, min(limit, 100)))
    return {"accounts": [account.to_dict() for account in accounts]}


@router.get("/benchmark-groups", summary="对标分组选择项", description="返回对标分组的中文展示选项。")
def benchmark_group_options(
    q: str | None = None,
    platform: str | None = None,
    vertical: str | None = None,
    limit: int = 50,
) -> dict:
    with session_scope(Settings().database_url) as session:
        groups = list_benchmark_group_options(
            session,
            q=q,
            platform=platform,
            vertical=vertical,
            limit=max(1, min(limit, 100)),
        )
    return {"groups": [group.to_dict() for group in groups]}
