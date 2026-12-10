from datetime import UTC, datetime
from typing import Any

from creator_assistant.platforms.base import CollectorResult, PlatformCollector
from creator_assistant.platforms.live_collect import extract_creator_payload
from creator_assistant.schemas.common import RawRecord


class YoutubeCollector(PlatformCollector):
    """YouTube collector: live collection via yt-dlp (no fixture/anti-bot needed).

    yt-dlp's ``--flat-playlist`` against a channel URL returns the creator +
    video entries; ``live_collect.extract_creator_payload`` does the heavy
    lifting and normalizes the payload into the ``videos``-keyed shape that
    ``normalize_content_items`` reads.
    """

    _platform_name = "youtube"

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
