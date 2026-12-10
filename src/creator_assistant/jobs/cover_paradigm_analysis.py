"""Persist multimodal cover analyses and aggregate account or vertical paradigms."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from creator_assistant.config import Settings
from creator_assistant.cover_semantics.aggregation import (
    aggregate_account_cover_paradigm,
    aggregate_vertical_cover_paradigm,
)
from creator_assistant.cover_semantics.analyzer import analyze_single_cover
from creator_assistant.cover_semantics.repositories import load_cover_candidates
from creator_assistant.cover_semantics.schemas import SingleCoverAnalysis
from creator_assistant.db.models import BenchmarkGroup, ContentMultimodalAnalysis
from creator_assistant.db.repositories import (
    create_content_multimodal_analysis,
    create_creator_paradigm,
)
from creator_assistant.multimodal.client import MultimodalClient
from creator_assistant.multimodal.schemas import MultimodalAnalysisResult

Progress = Callable[..., None]
_COVER_MODEL_NAME = "cover_semantics"


def run_cover_paradigm_analysis(
    session: Session,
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
    client: MultimodalClient,
    progress: Progress | None = None,
) -> dict:
    """Analyze candidate covers, persist every result, then aggregate paradigms.

    ``skip_existing`` skips only the latest successful cover-semantics row. Its
    stored analysis is re-used for aggregation, while prior failures are retried.
    """
    if scope not in {"account", "vertical"}:
        raise ValueError("scope must be 'account' or 'vertical'")

    progress = progress or (lambda *args, **kwargs: None)
    settings = Settings()
    now = datetime.now(UTC)
    summary = {
        "analyzed": 0,
        "failed": 0,
        "skipped": 0,
        "account_paradigms": 0,
        "vertical_paradigms": 0,
    }
    account_paradigms = []
    for platform, creator_id in _resolve_targets(
        session,
        platforms=platforms,
        creator_ids=creator_ids,
        benchmark_group_ids=benchmark_group_ids,
    ):
        progress("loading_content", "info", f"读取 {creator_id} 的封面样本")
        candidates = load_cover_candidates(
            session,
            platform=platform,
            creator_id=creator_id,
            limit=items_per_creator,
        )
        progress(
            "loading_content",
            "info",
            f"找到 {len(candidates)} 个封面候选，准备分析 {min(len(candidates), items_per_creator)} 个",
            {
                "platform": platform,
                "creator_id": creator_id,
                "candidate_count": len(candidates),
                "items_per_creator": items_per_creator,
            },
        )
        if not candidates:
            raise ValueError(
                f"未找到封面候选：平台 {platform} 下的账号 {creator_id} 没有可分析内容或封面 URL。"
                "请检查平台与账号是否匹配，或先导入/采集带封面链接的内容。"
            )
        analyses: list[SingleCoverAnalysis] = []
        failed = 0
        for candidate in candidates:
            existing = _latest_successful_cover_analysis(
                session,
                candidate.platform,
                candidate.creator_id,
                candidate.content_id,
            )
            if skip_existing and existing is not None:
                try:
                    analyses.append(SingleCoverAnalysis.model_validate(existing.cover_style_json))
                    summary["skipped"] += 1
                    continue
                except ValueError:
                    # Re-analyze legacy or malformed rows rather than omitting them from the paradigm.
                    pass

            progress(
                "calling_model",
                "info",
                f"分析封面 {candidate.content_id}",
                {"content_id": candidate.content_id},
            )
            analysis = analyze_single_cover(
                client=client,
                platform=candidate.platform,
                creator_id=candidate.creator_id,
                content_id=candidate.content_id,
                title=candidate.title,
                cover_url=candidate.cover_url,
                metrics=candidate.metrics if include_metrics else {},
            )
            analyses.append(analysis)
            if analysis.status == "success":
                create_content_multimodal_analysis(
                    session,
                    platform=candidate.platform,
                    creator_id=candidate.creator_id,
                    content_id=candidate.content_id,
                    model_provider=settings.multimodal_provider,
                    model_name=_COVER_MODEL_NAME,
                    input_modalities=["image"],
                    analysis_status="success",
                    result=MultimodalAnalysisResult(
                        cover_style=analysis.model_dump(mode="json"),
                        raw_model_response=analysis.raw_model_response,
                    ),
                )
                summary["analyzed"] += 1
            else:
                create_content_multimodal_analysis(
                    session,
                    platform=candidate.platform,
                    creator_id=candidate.creator_id,
                    content_id=candidate.content_id,
                    model_provider=settings.multimodal_provider,
                    model_name=_COVER_MODEL_NAME,
                    input_modalities=["image"],
                    analysis_status="failed",
                    error_message=analysis.error,
                )
                failed += 1
                summary["failed"] += 1

        account = aggregate_account_cover_paradigm(
            platform=platform,
            creator_id=creator_id,
            analyses=analyses,
            requested_items=items_per_creator,
            failed_items=failed,
            template_count=template_count,
        )
        create_creator_paradigm(
            session,
            creator_id=creator_id,
            platform=platform,
            paradigm_type="cover_multimodal",
            paradigm_data=account.model_dump(mode="json"),
            generated_at=now,
        )
        account_paradigms.append(account)
        summary["account_paradigms"] += 1

    if scope == "vertical" and vertical:
        vertical_result = aggregate_vertical_cover_paradigm(
            vertical=vertical,
            account_paradigms=account_paradigms,
            template_count=template_count,
        )
        create_creator_paradigm(
            session,
            creator_id=f"vertical:{_slug(vertical)}",
            platform=platforms[0] if len(platforms) == 1 else "mixed",
            paradigm_type="cover_vertical",
            paradigm_data=vertical_result.model_dump(mode="json"),
            generated_at=now,
        )
        summary["vertical_paradigms"] += 1
    progress("saving_results", "info", "封面范式分析结果已保存", dict(summary))
    return summary


def _resolve_targets(
    session: Session,
    *,
    platforms: list[str],
    creator_ids: list[str],
    benchmark_group_ids: list[int],
) -> list[tuple[str, str]]:
    targets = [(platform, creator_id) for platform in platforms for creator_id in creator_ids]
    if benchmark_group_ids:
        groups = (
            session.query(BenchmarkGroup)
            .filter(BenchmarkGroup.id.in_(benchmark_group_ids))
            .order_by(BenchmarkGroup.id)
            .all()
        )
        for group in groups:
            if group.platform in platforms:
                targets.extend((group.platform, creator_id) for creator_id in group.creator_ids)
    return list(dict.fromkeys(targets))


def _latest_successful_cover_analysis(
    session: Session, platform: str, creator_id: str, content_id: str
) -> ContentMultimodalAnalysis | None:
    return (
        session.query(ContentMultimodalAnalysis)
        .filter_by(
            platform=platform,
            creator_id=creator_id,
            content_id=content_id,
            model_name=_COVER_MODEL_NAME,
            analysis_status="success",
        )
        .order_by(ContentMultimodalAnalysis.created_at.desc(), ContentMultimodalAnalysis.id.desc())
        .first()
    )


def _slug(value: str) -> str:
    return "".join(char.lower() if char.isalnum() else "_" for char in value).strip("_") or "vertical"
