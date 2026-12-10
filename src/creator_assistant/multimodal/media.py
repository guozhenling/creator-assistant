"""Media-input preparation for multimodal analysis (Task 3).

Extracts cover/video/audio URLs from a ContentItem's ``video_details`` JSON.
cover_url may live under ``cover_url`` or ``cover``; video under ``video_url``
or ``url``; audio under ``audio_url``. Returns None when absent so the analyzer
can skip that modality rather than crash.
"""

from __future__ import annotations

from creator_assistant.db.models import ContentItem


def extract_media_urls(item: ContentItem) -> dict[str, str | None]:
    details = item.video_details if isinstance(item.video_details, dict) else {}
    return {
        "cover_url": details.get("cover_url") or details.get("cover"),
        "video_url": details.get("video_url") or details.get("url"),
        "audio_url": details.get("audio_url"),
    }
