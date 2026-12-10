from datetime import UTC, datetime
from typing import Any

from creator_assistant.platforms.base import CollectorResult, PlatformCollector
from creator_assistant.platforms.live_collect import extract_creator_payload
from creator_assistant.schemas.common import RawRecord


class DouyinCollector(PlatformCollector):
    _platform_name = "douyin"

    @property
    def platform_name(self) -> str:
        return self._platform_name

    def collect_creator_bundle(self, external_id: str) -> CollectorResult:
        payload = extract_creator_payload(self.platform_name, external_id)
        return self.parse_creator_payload(payload)

    def parse_creator_payload(self, payload: dict[str, Any]) -> CollectorResult:
        creator = payload["creator"]
        record = RawRecord(
            platform=self.platform_name,
            record_type="creator",
            external_id=str(creator["external_id"]),
            payload=payload,
            collected_at=datetime.now(UTC),
        )
        return CollectorResult(records=[record])
