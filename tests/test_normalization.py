from creator_assistant.normalization import normalize_content_items, normalize_creator_record
from creator_assistant.schemas.common import RawRecord


def test_normalize_creator_record_maps_platform_payload() -> None:
    record = RawRecord(
        platform="douyin",
        record_type="creator",
        external_id="abc",
        payload={
            "creator_id": "abc",
            "nickname": "Alice",
            "profile_url": "https://x",
            "bio": "Creator bio",
            "creator": {"followers": 1200},
        },
        collected_at="2026-06-30T00:00:00Z",
    )

    creator = normalize_creator_record(record)

    assert creator.platform == "douyin"
    assert creator.creator_id == "abc"
    assert creator.nickname == "Alice"
    assert creator.profile_url == "https://x"
    assert creator.bio == "Creator bio"
    assert creator.follower_count == 1200


def test_normalize_creator_record_uses_defaults_for_optional_fields() -> None:
    record = RawRecord(
        platform="douyin",
        record_type="creator",
        external_id="abc",
        payload={"creator_id": "abc"},
        collected_at="2026-06-30T00:00:00Z",
    )

    creator = normalize_creator_record(record)

    assert creator.nickname == ""
    assert creator.profile_url == ""
    assert creator.bio is None


def test_normalize_creator_record_coerces_creator_id_to_string() -> None:
    record = RawRecord(
        platform="douyin",
        record_type="creator",
        external_id="123",
        payload={"creator_id": 123},
        collected_at="2026-06-30T00:00:00Z",
    )

    creator = normalize_creator_record(record)

    assert creator.creator_id == "123"


def test_normalize_content_items_maps_douyin_posts() -> None:
    record = RawRecord(
        platform="douyin",
        record_type="creator",
        external_id="douyin_123456",
        payload={
            "creator": {"external_id": "douyin_123456"},
            "posts": [
                {
                    "external_id": "video_1001",
                    "title": "Night market skewers",
                    "like_count": 3421,
                }
            ],
        },
        collected_at="2026-06-30T00:00:00Z",
    )

    items = normalize_content_items(record)

    assert len(items) == 1
    assert items[0].platform == "douyin"
    assert items[0].content_id == "video_1001"
    assert items[0].creator_id == "douyin_123456"


def test_normalize_content_items_maps_xiaohongshu_notes() -> None:
    record = RawRecord(
        platform="xiaohongshu",
        record_type="creator",
        external_id="xhs_654321",
        payload={
            "creator_id": "xhs_654321",
            "notes": [
                {
                    "external_id": "note_2001",
                    "title": "Weekend cafe guide",
                    "like_count": 887,
                }
            ],
        },
        collected_at="2026-06-30T00:00:00Z",
    )

    items = normalize_content_items(record)

    assert len(items) == 1
    assert items[0].platform == "xiaohongshu"
    assert items[0].content_id == "note_2001"
    assert items[0].creator_id == "xhs_654321"


def test_normalize_content_items_maps_youtube_videos() -> None:
    """YouTube payload uses the ``videos`` key (douyin=posts, xiaohongshu=notes)."""
    record = RawRecord(
        platform="youtube",
        record_type="creator",
        external_id="UC_youtube_123456",
        payload={
            "creator": {"external_id": "UC_youtube_123456"},
            "videos": [
                {
                    "external_id": "yt_video_1001",
                    "title": "5 AI tools that saved me 10 hours a week",
                    "like_count": 8200,
                    "view_count": 240000,
                    "cover_url": "https://i.ytimg.com/vi/yt_video_1001/hqdefault.jpg",
                    "topic_tags": ["AI工具", "效率"],
                }
            ],
        },
        collected_at="2026-06-30T00:00:00Z",
    )

    items = normalize_content_items(record)

    assert len(items) == 1
    item = items[0]
    assert item.platform == "youtube"
    assert item.content_id == "yt_video_1001"
    assert item.creator_id == "UC_youtube_123456"
    assert item.like_count == 8200
    assert item.view_count == 240000
    # Layer B fields carried through video_details for the cover-paradigm + evidence loader.
    details = item.video_details
    assert details is not None
    assert details["cover_url"] == "https://i.ytimg.com/vi/yt_video_1001/hqdefault.jpg"
    assert details["topic_tags"] == ["AI工具", "效率"]


def test_normalize_content_items_maps_douyin_metric_fields() -> None:
    record = RawRecord(
        platform="douyin",
        record_type="creator",
        external_id="sec_uid_1",
        payload={
            "creator": {"external_id": "sec_uid_1"},
            "posts": [
                {
                    "external_id": "aweme_1",
                    "title": "夜市烤串",
                    "like_count": 3421,
                    "comment_count": 128,
                    "share_count": 56,
                    "collect_count": 230,
                    "play_count": 89000,
                    "create_time": "2026-06-28T10:00:00Z",
                }
            ],
        },
        collected_at="2026-06-30T00:00:00Z",
    )

    items = normalize_content_items(record)

    assert len(items) == 1
    item = items[0]
    assert item.like_count == 3421
    assert item.comment_count == 128
    assert item.share_count == 56
    assert item.favorite_count == 230  # collect_count -> favorite_count
    assert item.view_count == 89000  # play_count -> view_count
    assert item.create_time == "2026-06-28T10:00:00Z"
    assert item.video_details is None


def test_normalize_content_items_defaults_metric_fields_when_absent() -> None:
    record = RawRecord(
        platform="douyin",
        record_type="creator",
        external_id="sec_uid_1",
        payload={
            "creator": {"external_id": "sec_uid_1"},
            "posts": [{"external_id": "aweme_1", "title": "only title"}],
        },
        collected_at="2026-06-30T00:00:00Z",
    )

    items = normalize_content_items(record)

    assert items[0].like_count is None
    assert items[0].comment_count is None
    assert items[0].share_count is None
    assert items[0].favorite_count is None
    assert items[0].view_count is None
    assert items[0].create_time is None
    assert items[0].video_details is None


def test_normalize_content_items_packs_layer_b_video_details() -> None:
    record = RawRecord(
        platform="douyin",
        record_type="creator",
        external_id="sec_uid_1",
        payload={
            "creator": {"external_id": "sec_uid_1"},
            "posts": [
                {
                    "external_id": "aweme_1",
                    "title": "has video",
                    "video_url": "https://v.douyin.com/x.mp4",
                    "cover_url": "https://p.douyinpic.com/cover.jpeg",
                    "scenes": [{"index": 0, "start": 0}],
                    "speech_text": "今天带你们看看",
                }
            ],
        },
        collected_at="2026-06-30T00:00:00Z",
    )

    items = normalize_content_items(record)

    details = items[0].video_details
    assert details is not None
    assert details["video_url"] == "https://v.douyin.com/x.mp4"
    assert details["cover_url"] == "https://p.douyinpic.com/cover.jpeg"
    assert details["scenes"] == [{"index": 0, "start": 0}]
    assert details["speech_text"] == "今天带你们看看"


def test_normalize_content_items_packs_topic_tags_into_video_details():
    record = RawRecord(
        platform="douyin",
        record_type="creator",
        external_id="sec_uid_1",
        payload={
            "creator": {"external_id": "sec_uid_1"},
            "posts": [
                {
                    "external_id": "aweme_1",
                    "title": "AI工具让周报快10倍",
                    "topic_tags": ["AI工具", "新手", "效率"],
                }
            ],
        },
        collected_at="2026-06-30T00:00:00Z",
    )

    items = normalize_content_items(record)
    details = items[0].video_details
    assert details is not None
    assert details["topic_tags"] == ["AI工具", "新手", "效率"]
