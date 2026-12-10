import pytest

from creator_assistant.platforms.live_collect import (
    LiveCollectError,
    _build_profile_url,
    extract_creator_payload,
)


def _profile_html(title: str = "测试用户", user_id: str = "xhs_001") -> str:
    return f"""
    <html>
      <head>
        <title>{title} - 小红书</title>
        <meta name="description" content="{title}在「小红书」上有1.2万位粉丝，来「小红书」查看更多{title}分享的视频和笔记" />
      </head>
      <body>
        <script>window.__INITIAL_STATE__={{"user":{{"notes":[[{{"noteCard":{{"displayTitle":"标题A","noteId":"note-a","interactInfo":{{"likedCount":"123"}},"user":{{"userId":"{user_id}","nickname":"{title}"}}}}}},{{"noteCard":{{"displayTitle":"标题B","noteId":"note-b","interactInfo":{{"likedCount":"1.1万"}},"user":{{"userId":"{user_id}","nickname":"{title}"}}}}}}],[],[],[],[]]}}}}</script>
      </body>
    </html>
    """


def test_extract_creator_payload_for_xiaohongshu_requires_cookie_when_redirected_to_login(monkeypatch) -> None:
    monkeypatch.setattr(
        "creator_assistant.platforms.live_collect._fetch_profile_page",
        lambda url, headers: (
            "<html><body>登录后推荐更懂你的笔记</body></html>",
            "https://www.xiaohongshu.com/login?redirectPath=abc",
        ),
    )

    with pytest.raises(LiveCollectError, match="requires a logged-in cookie"):
        extract_creator_payload("xiaohongshu", "xhs_test_user")


def test_extract_creator_payload_for_xiaohongshu_parses_profile_and_notes(monkeypatch) -> None:
    html = _profile_html()
    monkeypatch.setattr(
        "creator_assistant.platforms.live_collect._fetch_profile_page",
        lambda url, headers: (html, url),
    )

    payload = extract_creator_payload("xiaohongshu", "xhs_test_user")

    assert payload["platform"] == "xiaohongshu"
    assert payload["creator_id"] == "xhs_001"
    assert payload["creator"]["display_name"] == "测试用户"
    assert payload["creator"]["followers"] == 12000
    assert len(payload["notes"]) == 2
    assert payload["notes"][0]["external_id"] == "note-a"
    assert payload["notes"][0]["title"] == "标题A"
    assert payload["notes"][1]["like_count"] == 11000


def test_extract_creator_payload_for_xiaohongshu_resolves_profile_url(monkeypatch) -> None:
    html = _profile_html(user_id="5816133e6a6a695dcfabaeac")
    monkeypatch.setattr(
        "creator_assistant.platforms.live_collect._fetch_profile_page",
        lambda url, headers: (html, url),
    )

    payload = extract_creator_payload(
        "xiaohongshu",
        "https://www.xiaohongshu.com/user/profile/5816133e6a6a695dcfabaeac",
    )

    assert payload["creator_id"] == "5816133e6a6a695dcfabaeac"


def test_extract_creator_payload_for_xiaohongshu_resolves_share_link(monkeypatch) -> None:
    html = _profile_html(title="分享用户", user_id="5816133e6a6a695dcfabaeac")

    def fake_fetch(url: str, headers: dict[str, str]) -> tuple[str, str]:
        if "xhslink.com" in url:
            return (
                '<html><body><a href="https://www.xiaohongshu.com/user/profile/5816133e6a6a695dcfabaeac">profile</a></body></html>',
                "https://xhslink.com/abc123",
            )
        return html, "https://www.xiaohongshu.com/user/profile/5816133e6a6a695dcfabaeac"

    monkeypatch.setattr(
        "creator_assistant.platforms.live_collect._fetch_profile_page",
        fake_fetch,
    )

    payload = extract_creator_payload("xiaohongshu", "https://xhslink.com/abc123")

    assert payload["creator_id"] == "5816133e6a6a695dcfabaeac"
    assert payload["creator"]["display_name"] == "分享用户"


def test_extract_creator_payload_for_xiaohongshu_resolves_red_id(monkeypatch) -> None:
    html = _profile_html(title="数字号用户", user_id="5816133e6a6a695dcfabaeac")
    monkeypatch.setattr(
        "creator_assistant.platforms.live_collect._search_xiaohongshu_profile_id_by_red_id",
        lambda red_id: "5816133e6a6a695dcfabaeac",
    )
    monkeypatch.setattr(
        "creator_assistant.platforms.live_collect._fetch_profile_page",
        lambda url, headers: (html, url),
    )

    payload = extract_creator_payload("xiaohongshu", "103482336")

    assert payload["creator_id"] == "5816133e6a6a695dcfabaeac"
    assert payload["creator"]["display_name"] == "数字号用户"


def _fake_yt_dlp_json() -> dict:
    """A minimal yt-dlp --dump-single-json --flat-playlist channel payload."""
    return {
        "channel": "AI Tools Lab",
        "channel_id": "UC_youtube_123456",
        "uploader_id": "@aitoolslab",
        "channel_follower_count": 96000,
        "webpage_url": "https://www.youtube.com/@aitoolslab",
        "entries": [
            {
                "id": "yt_video_1001",
                "title": "5 AI tools that saved me 10 hours a week",
                "view_count": 240000,
                "thumbnail": "https://i.ytimg.com/vi/yt_video_1001/hqdefault.jpg",
                "tags": ["AI工具", "效率"],
            },
            {
                "id": "yt_video_1002",
                "title": "I tried every AI writing assistant",
                "view_count": 156000,
                "thumbnails": [{"url": "https://i.ytimg.com/vi/yt_video_1002/hqdefault.jpg"}],
                "hashtags": ["AI写作", "测评"],
            },
        ],
    }


def test_build_profile_url_for_youtube() -> None:
    assert _build_profile_url("youtube", "@MrBeast") == "https://www.youtube.com/@MrBeast"
    assert _build_profile_url("youtube", "channel/UCxxxxxxx") == "https://www.youtube.com/channel/UCxxxxxxx"


def test_extract_creator_payload_for_youtube_normalizes_videos(monkeypatch) -> None:
    """yt-dlp path: a channel payload is normalized into the ``videos``-keyed shape
    the orchestrator + normalization expect, with cover_url + topic_tags carried."""
    monkeypatch.setattr(
        "creator_assistant.platforms.live_collect._run_yt_dlp",
        lambda url: _fake_yt_dlp_json(),
    )

    payload = extract_creator_payload("youtube", "@aitoolslab")

    assert payload["platform"] == "youtube"
    assert payload["creator"]["external_id"] == "UC_youtube_123456"
    assert payload["creator"]["display_name"] == "AI Tools Lab"
    assert payload["creator"]["handle"] == "@aitoolslab"
    assert payload["creator"]["followers"] == 96000
    assert payload["creator_id"] == "UC_youtube_123456"  # normalize_creator_record reads this key
    assert len(payload["videos"]) == 2
    first = payload["videos"][0]
    assert first["external_id"] == "yt_video_1001"
    assert first["title"] == "5 AI tools that saved me 10 hours a week"
    # like_count falls back to view_count when like_count is absent in flat mode.
    assert first["like_count"] == 240000
    assert first["play_count"] == 240000  # view_count -> play_count (douyin-shaped key)
    assert first["cover_url"] == "https://i.ytimg.com/vi/yt_video_1001/hqdefault.jpg"
    assert first["topic_tags"] == ["AI工具", "效率"]
    # thumbnails-list form + hashtags key both resolve.
    second = payload["videos"][1]
    assert second["cover_url"] == "https://i.ytimg.com/vi/yt_video_1002/hqdefault.jpg"
    assert second["topic_tags"] == ["AI写作", "测评"]


def test_extract_creator_payload_for_youtube_accepts_full_url(monkeypatch) -> None:
    """A full URL skips _build_profile_url and is passed straight to yt-dlp.

    The flat payload here already has view_count set, so enrichment is skipped
    (only the flat channel call is made).
    """
    captured: list[str] = []

    def fake_run(url: str, *, flat: bool = True, **_kwargs) -> dict:
        captured.append(url)
        return _fake_yt_dlp_json()

    monkeypatch.setattr("creator_assistant.platforms.live_collect._run_yt_dlp", fake_run)

    extract_creator_payload("youtube", "https://www.youtube.com/@aitoolslab")

    assert captured == ["https://www.youtube.com/@aitoolslab"]


def _fake_yt_dlp_json_metricless() -> dict:
    """A flat-playlist channel payload where per-video engagement is missing
    (the real YouTube behavior that triggers per-video enrichment)."""
    base = _fake_yt_dlp_json()
    for entry in base["entries"]:
        entry["view_count"] = None
    return base


def test_extract_creator_payload_for_youtube_enriches_metricless_entries(monkeypatch) -> None:
    """Flat-playlist entries come back view/like-less; a second per-video fetch
    fills in real view/like/comment/tags. The enrichment only runs when needed."""
    run_calls: list[tuple[str, bool]] = []

    def fake_run(url: str, *, flat: bool = True, **_kwargs) -> dict:
        run_calls.append((url, flat))
        if flat:
            return _fake_yt_dlp_json_metricless()
        # Non-flat per-video fetch: parse the id out of watch?v=<id>.
        video_id = url.rsplit("=", 1)[-1]
        details = {
            "yt_video_1001": {
                "id": "yt_video_1001",
                "view_count": 240000,
                "like_count": 8200,
                "comment_count": 412,
                "thumbnail": "https://i.ytimg.com/vi/yt_video_1001/maxresdefault.jpg",
                "tags": ["AI工具", "效率", "教程"],
            },
            "yt_video_1002": {
                "id": "yt_video_1002",
                "view_count": 156000,
                "like_count": 5400,
                "comment_count": 98,
                "thumbnail": "https://i.ytimg.com/vi/yt_video_1002/maxresdefault.jpg",
                "tags": ["AI写作"],
            },
        }
        return details[video_id]

    monkeypatch.setattr("creator_assistant.platforms.live_collect._run_yt_dlp", fake_run)

    payload = extract_creator_payload("youtube", "@aitoolslab")

    videos = payload["videos"]
    assert len(videos) == 2
    first = videos[0]
    assert first["play_count"] == 240000  # view_count → play_count
    assert first["like_count"] == 8200  # real like, not the view fallback
    assert first["comment_count"] == 412
    assert first["cover_url"] == "https://i.ytimg.com/vi/yt_video_1001/maxresdefault.jpg"
    assert first["topic_tags"] == ["AI工具", "效率", "教程"]
    # One flat channel call + two non-flat per-video calls.
    assert sum(1 for _, flat in run_calls if not flat) == 2
    assert any(flat for _, flat in run_calls)


def test_extract_creator_payload_for_youtube_skips_enrichment_when_metrics_present(monkeypatch) -> None:
    """If the flat payload already has view/like (e.g. a re-run with cached data),
    no per-video fetch is made."""
    run_calls: list[bool] = []

    def fake_run(url: str, *, flat: bool = True, **_kwargs) -> dict:
        run_calls.append(flat)
        return _fake_yt_dlp_json()  # entries have view_count set

    monkeypatch.setattr("creator_assistant.platforms.live_collect._run_yt_dlp", fake_run)

    extract_creator_payload("youtube", "@aitoolslab")

    assert run_calls == [True]  # only the flat call, no enrichment


def test_extract_creator_payload_for_youtube_tolerates_enrichment_failure(monkeypatch) -> None:
    """A per-video fetch that raises is skipped — the item keeps its flat values."""

    def fake_run(url: str, *, flat: bool = True, **_kwargs) -> dict:
        if flat:
            return _fake_yt_dlp_json_metricless()
        raise LiveCollectError("per-video fetch blew up")

    monkeypatch.setattr("creator_assistant.platforms.live_collect._run_yt_dlp", fake_run)

    payload = extract_creator_payload("youtube", "@aitoolslab")

    # Enrichment failed for every video → items keep flat values (no crash).
    assert len(payload["videos"]) == 2
    for video in payload["videos"]:
        assert video["title"]  # title survived from flat
        assert video["cover_url"]  # thumbnail survived from flat
