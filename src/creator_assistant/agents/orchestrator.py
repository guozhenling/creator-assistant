from dataclasses import asdict
from pathlib import Path

from sqlalchemy.orm import Session

from creator_assistant.agents.reporting import build_daily_report, build_preview_report
from creator_assistant.agents.signal_generation import generate_signals
from creator_assistant.config import load_benchmark_groups
from creator_assistant.db.repositories import (
    create_job_run,
    create_metric_snapshot,
    create_signal_event,
    finish_job_run,
    upsert_content_item,
    upsert_creator,
)
from creator_assistant.fixture_sources import FixtureSourceRegistry
from creator_assistant.normalization import (
    NormalizedContentItem,
    NormalizedCreator,
    normalize_content_items,
    normalize_creator_record,
)
from creator_assistant.platforms.douyin import DouyinCollector
from creator_assistant.platforms.xiaohongshu import XiaohongshuCollector
from creator_assistant.platforms.youtube import YoutubeCollector
from creator_assistant.workbench.types import ProgressCallback, null_progress


class Orchestrator:
    def __init__(self, collectors: dict | None = None, fixture_registry: FixtureSourceRegistry | None = None):
        self.collectors = collectors or {
            "douyin": DouyinCollector(),
            "xiaohongshu": XiaohongshuCollector(),
            "youtube": YoutubeCollector(),
        }
        self.fixture_registry = fixture_registry or FixtureSourceRegistry()

    def run_daily(
        self,
        platforms: list[str],
        benchmark_group_ids: list[int],
        session: Session | None = None,
        config_path: Path | None = None,
        progress: ProgressCallback | None = None,
    ) -> dict:
        report_progress = progress or null_progress
        report_progress("validating", "info", "正在校验参数")
        config_path = config_path or Path(__file__).resolve().parents[3] / "config" / "benchmark_groups.example.yaml"
        groups = load_benchmark_groups(config_path)
        selected_groups = self._select_benchmark_groups(
            groups=groups,
            platforms=platforms,
            benchmark_group_ids=benchmark_group_ids,
        )

        payloads_by_platform: dict[str, list[dict]] = {}
        for group in selected_groups:
            platform = group["platform"]
            payloads_by_platform.setdefault(platform, [])
            for creator_id in group["creator_ids"]:
                payloads_by_platform[platform].append(self.fixture_registry.load_payload(platform, creator_id))

        summary = self.run_fixture_preview(payloads_by_platform, session=session, progress=report_progress)
        summary["benchmark_groups"] = [group["group_name"] for group in selected_groups]
        report_progress("writing_report", "info", "正在生成日报")
        summary["daily_report"] = build_daily_report(
            breakout_items=[
                signal["reason"] for signal in summary["signals"] if signal["signal_type"] == "breakout_content"
            ],
            rising_topics=[],
            growth_creators=[
                signal["reason"] for signal in summary["signals"] if signal["signal_type"] == "creator_momentum"
            ],
        )
        return summary

    def run_fixture_preview(
        self,
        payloads_by_platform: dict[str, list[dict]],
        session: Session | None = None,
        progress: ProgressCallback | None = None,
    ) -> dict:
        report_progress = progress or null_progress
        report_progress("normalizing", "info", "正在归一化内容数据")
        normalized_creators: list[dict] = []
        normalized_content_items: list[dict] = []
        warnings: list[str] = []
        jobs_started = 0
        persisted_creators = 0
        persisted_content_items = 0
        persisted_job_runs = 0
        persisted_signal_events = 0
        persisted_metric_snapshots = 0

        for platform, payloads in payloads_by_platform.items():
            collector = self.collectors.get(platform)
            if collector is None:
                warnings.append(f"Unsupported platform: {platform}")
                continue

            jobs_started += 1
            job_run = None
            if session is not None:
                job_run = create_job_run(
                    session,
                    job_name=f"preview:{platform}",
                    job_type="preview_fixture",
                    details={"payload_count": len(payloads), "platform": platform},
                )
                persisted_job_runs += 1

            platform_creator_count = 0
            platform_content_count = 0
            for payload in payloads:
                result = collector.parse_creator_payload(payload)
                warnings.extend(result.warnings)
                for record in result.records:
                    if record.record_type == "creator":
                        normalized_creator = normalize_creator_record(record)
                        normalized_items = normalize_content_items(record)
                        normalized_creators.append(asdict(normalized_creator))
                        normalized_content_items.extend(asdict(item) for item in normalized_items)

                        if session is not None:
                            persisted_creators += self._persist_creator(session, normalized_creator)
                            persisted_metric_snapshots += self._persist_creator_metrics(
                                session, normalized_creator, record.collected_at
                            )
                            persisted_content_items += self._persist_content_items(
                                session,
                                normalized_items,
                            )
                            persisted_metric_snapshots += self._persist_content_metrics(
                                session, normalized_items, record.collected_at
                            )
                            platform_creator_count += 1
                            platform_content_count += len(normalized_items)

            if session is not None and job_run is not None:
                finish_job_run(
                    session,
                    job_run,
                    status="completed",
                    details={
                        "creator_count": platform_creator_count,
                        "content_item_count": platform_content_count,
                        "warning_count": len(warnings),
                    },
                )

        report_progress("analyzing", "info", "正在生成信号")
        signals = generate_signals(
            normalized_creators=normalized_creators,
            normalized_content_items=normalized_content_items,
        )

        if session is not None:
            for signal in signals:
                create_signal_event(
                    session,
                    signal_type=signal["signal_type"],
                    platform=signal["platform"],
                    entity_id=signal["entity_id"],
                    score=signal["score"],
                    reason=signal["reason"],
                )
                persisted_signal_events += 1

        report_progress("writing_report", "info", "正在生成报告")
        report = build_preview_report(
            normalized_creators=normalized_creators,
            normalized_content_items=normalized_content_items,
            warnings=warnings,
        )

        return {
            "jobs_started": jobs_started,
            "signals_generated": len(signals),
            "warnings": warnings,
            "normalized_creators": normalized_creators,
            "normalized_content_items": normalized_content_items,
            "signals": signals,
            "persisted": {
                "creators": persisted_creators,
                "content_items": persisted_content_items,
                "job_runs": persisted_job_runs,
                "signal_events": persisted_signal_events,
                "metric_snapshots": persisted_metric_snapshots,
            },
            "report": report,
        }

    def run_config_preview(self, config_path: Path, progress: ProgressCallback | None = None) -> dict:
        report_progress = progress or null_progress
        report_progress("validating", "info", "正在读取配置")
        groups = load_benchmark_groups(config_path)
        payloads_by_platform: dict[str, list[dict]] = {}

        for group in groups:
            platform = group["platform"]
            payloads_by_platform.setdefault(platform, [])
            for creator_id in group["creator_ids"]:
                payloads_by_platform[platform].append(self.fixture_registry.load_payload(platform, creator_id))

        summary = self.run_fixture_preview(payloads_by_platform, progress=report_progress)
        summary["benchmark_groups"] = [group["group_name"] for group in groups]
        return summary

    def run_manual_collect(
        self,
        platform: str,
        creator_ids: list[str],
        session: Session | None = None,
        progress: ProgressCallback | None = None,
    ) -> dict:
        report_progress = progress or null_progress
        report_progress("validating", "info", "正在校验参数")
        collector = self.collectors.get(platform)
        if collector is None:
            raise ValueError(f"Unsupported platform: {platform}")

        payloads: list[dict] = []
        warnings: list[str] = []
        for creator_id in creator_ids:
            report_progress(
                "collecting",
                "info",
                f"正在采集 {platform} 账号 {creator_id}",
            )
            result = collector.collect_creator_bundle(creator_id)
            payloads.extend(record.payload for record in result.records if record.record_type == "creator")
            warnings.extend(result.warnings)

        summary = self.run_fixture_preview({platform: payloads}, session=session, progress=report_progress)
        summary["warnings"] = [*warnings, *summary["warnings"]]
        summary["requested_creator_ids"] = creator_ids
        summary["collection_mode"] = "manual_creator_ids"
        return summary

    @staticmethod
    def _select_benchmark_groups(
        groups: list[dict],
        platforms: list[str],
        benchmark_group_ids: list[int],
    ) -> list[dict]:
        selected_groups = [
            group
            for index, group in enumerate(groups, start=1)
            if group["platform"] in platforms and (not benchmark_group_ids or index in benchmark_group_ids)
        ]
        return selected_groups

    @staticmethod
    def _persist_creator(session: Session, creator: NormalizedCreator) -> int:
        upsert_creator(session, creator)
        return 1

    @staticmethod
    def _persist_creator_metrics(session: Session, creator: NormalizedCreator, snapshot_time) -> int:
        if creator.follower_count is None:
            return 0
        create_metric_snapshot(
            session,
            entity_type="creator",
            entity_id=creator.creator_id,
            snapshot_time=snapshot_time,
            follower_count=creator.follower_count,
        )
        return 1

    @staticmethod
    def _persist_content_items(session: Session, items: list[NormalizedContentItem]) -> int:
        for item in items:
            upsert_content_item(session, item)
        return len(items)

    @staticmethod
    def _persist_content_metrics(session: Session, items: list[NormalizedContentItem], snapshot_time) -> int:
        count = 0
        for item in items:
            has_any = any(
                v is not None
                for v in (
                    item.view_count,
                    item.like_count,
                    item.comment_count,
                    item.share_count,
                    item.favorite_count,
                )
            )
            if not has_any:
                continue
            create_metric_snapshot(
                session,
                entity_type="content",
                entity_id=item.content_id,
                snapshot_time=snapshot_time,
                view_count=item.view_count,
                like_count=item.like_count,
                comment_count=item.comment_count,
                share_count=item.share_count,
                favorite_count=item.favorite_count,
            )
            count += 1
        return count
