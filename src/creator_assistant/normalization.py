from dataclasses import dataclass

from creator_assistant.schemas.common import RawRecord


@dataclass
class NormalizedCreator:
    platform: str
    creator_id: str
    nickname: str
    profile_url: str
    bio: str | None = None
    follower_count: int | None = None


@dataclass
class NormalizedContentItem:
    platform: str
    content_id: str
    creator_id: str
    title: str
    like_count: int | None = None
    comment_count: int | None = None
    share_count: int | None = None
    favorite_count: int | None = None
    view_count: int | None = None
    create_time: str | None = None
    # Layer B interface: {video_url, scenes, speech_text} when present in the
    # payload. Stored on ContentItem.video_details, not read by current agents.
    video_details: dict | None = None


def normalize_creator_record(record: RawRecord) -> NormalizedCreator:
    creator_payload = record.payload.get("creator", {})

    return NormalizedCreator(
        platform=record.platform,
        creator_id=str(
            record.payload.get(
                "creator_id",
                creator_payload.get("external_id", record.external_id),
            )
        ),
        nickname=record.payload.get(
            "nickname",
            creator_payload.get("display_name", ""),
        ),
        profile_url=record.payload.get("profile_url", ""),
        bio=record.payload.get("bio"),
        follower_count=creator_payload.get("followers"),
    )


def normalize_content_items(record: RawRecord) -> list[NormalizedContentItem]:
    if record.platform == "douyin":
        items = record.payload.get("posts", [])
    elif record.platform == "xiaohongshu":
        items = record.payload.get("notes", [])
    elif record.platform == "youtube":
        items = record.payload.get("videos", [])
    else:
        items = []

    creator_id = str(
        record.payload.get(
            "creator_id",
            record.payload.get("creator", {}).get("external_id", record.external_id),
        )
    )

    return [
        NormalizedContentItem(
            platform=record.platform,
            content_id=str(item["external_id"]),
            creator_id=creator_id,
            title=item.get("title", ""),
            like_count=item.get("like_count"),
            comment_count=item.get("comment_count"),
            share_count=item.get("share_count"),
            favorite_count=item.get("collect_count"),
            # douyin payloads use ``play_count``; youtube/imports may use the
            # natural ``view_count``. Accept either so imported JSON works
            # regardless of which key the source chose.
            view_count=item.get("play_count") if item.get("play_count") is not None else item.get("view_count"),
            create_time=item.get("create_time"),
            video_details=_extract_video_details(item),
        )
        for item in items
    ]


def _extract_video_details(item: dict) -> dict | None:
    """Pack Layer B fields into a dict if any present.

    Includes cover_url so the cover-paradigm agent can run from a real import
    (cover_url isn't a first-class ContentItem column — it rides in video_details).
    Also packs ``topic_tags`` so the content-decision evidence loader has real
    topic signals without re-reading the raw payload.
    """
    video_url = item.get("video_url")
    cover_url = item.get("cover_url")
    scenes = item.get("scenes")
    speech_text = item.get("speech_text")
    topic_tags = item.get("topic_tags")
    if not any([video_url, cover_url, scenes, speech_text, topic_tags]):
        return None
    details: dict = {}
    if video_url:
        details["video_url"] = video_url
    if cover_url:
        details["cover_url"] = cover_url
    if scenes:
        details["scenes"] = scenes
    if speech_text:
        details["speech_text"] = speech_text
    if topic_tags:
        details["topic_tags"] = list(topic_tags)
    return details
