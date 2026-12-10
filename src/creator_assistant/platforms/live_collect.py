from html import unescape
import json
from pathlib import Path
import re
import shutil
import subprocess
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from creator_assistant.config import Settings


class LiveCollectError(RuntimeError):
    """Raised when live collection cannot produce a usable payload."""


def extract_creator_payload(platform: str, external_id: str) -> dict:
    if platform == "xiaohongshu":
        resolved_id, url = _resolve_xiaohongshu_profile_target(external_id)
        return _extract_xiaohongshu_payload(resolved_id, url)
    url = external_id if external_id.startswith(("http://", "https://")) else _build_profile_url(platform, external_id)
    raw = _run_yt_dlp(url)
    return _normalize_yt_dlp_payload(platform, external_id, url, raw)


def _build_profile_url(platform: str, external_id: str) -> str:
    if platform == "douyin":
        return f"https://www.douyin.com/user/{external_id}"
    if platform == "xiaohongshu":
        return f"https://www.xiaohongshu.com/user/profile/{external_id}"
    if platform == "youtube":
        # Accept both "@handle" and "channel/UC..." forms; a leading slash is
        # tolerated. Full URLs skip this branch entirely (startswith http above).
        return f"https://www.youtube.com/{external_id.lstrip('/')}"
    raise LiveCollectError(f"Unsupported live collection platform: {platform}")


def _run_yt_dlp(url: str, *, flat: bool = True, playlist_end: int = 8) -> dict:
    """Run yt-dlp and return its parsed JSON payload.

    ``flat=True`` (default) lists a channel's recent videos cheaply but omits
    per-video engagement (view/like/comment) — only id/title/duration/thumbnail.
    ``flat=False`` fetches one video's full metadata (``--skip-download``) and
    is the path used to enrich flat entries that came back metric-less.
    """
    binary = shutil.which("yt-dlp")
    if not binary:
        raise LiveCollectError("yt-dlp is not installed or not on PATH.")

    command = [binary, "--dump-single-json"]
    if flat:
        command += ["--flat-playlist", "--playlist-end", str(playlist_end)]
    else:
        # Single-video mode: don't download the media, just dump metadata.
        command += ["--skip-download"]
    command.append(url)
    try:
        completed = subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True,
        )
    except subprocess.CalledProcessError as exc:
        stderr = (exc.stderr or "").strip()
        if "Unsupported URL" in stderr:
            raise LiveCollectError(
                "Profile live collection is not supported by the current yt-dlp path. "
                "This request did not fall back to fixture data."
            ) from exc
        raise LiveCollectError(stderr or f"yt-dlp failed for {url}") from exc

    try:
        return json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise LiveCollectError("yt-dlp returned invalid JSON output.") from exc


# yt-dlp --flat-playlist lists a channel's videos cheaply but omits per-video
# engagement metrics. To score topics on real view/like/comment data we re-fetch
# the top few videos in non-flat mode. Cap the count: a large channel has
# hundreds of videos and fetching each is a network round-trip — the top-N is
# what the scoring/planner actually consume anyway.
_MAX_DETAIL_FETCH = 15


def _fetch_video_details(video_ids: list[str]) -> dict[str, dict]:
    """Fetch full metadata (view/like/comment/tags/cover) for a batch of video ids.

    One yt-dlp call per video (non-flat, --skip-download). Failures on any single
    video are tolerated — that video just won't be enriched, and the caller
    keeps the flat-playlist title/thumbnail. Returns a {video_id: detail} map.
    """
    enriched: dict[str, dict] = {}
    for video_id in video_ids[:_MAX_DETAIL_FETCH]:
        url = f"https://www.youtube.com/watch?v={video_id}"
        try:
            detail = _run_yt_dlp(url, flat=False)
        except LiveCollectError:
            continue  # tolerate per-video failures; keep what flat gave us
        if isinstance(detail, dict) and detail.get("id"):
            enriched[str(detail["id"])] = detail
    return enriched


def _extract_xiaohongshu_payload(external_id: str, url: str) -> dict:
    html, final_url = _fetch_profile_page(url, _build_xiaohongshu_headers())
    state = _extract_initial_state(html)
    payload = _normalize_xiaohongshu_payload(external_id, final_url, html, state)

    has_real_profile = bool(
        payload["creator"]["display_name"] != external_id or payload["creator"]["followers"] or payload["notes"]
    )
    if "/login" in final_url or (not has_real_profile and "登录后推荐更懂你的笔记" in html):
        raise LiveCollectError(
            "Xiaohongshu live collection currently requires a logged-in cookie. "
            "Set XIAOHONGSHU_COOKIE and retry. This request did not fall back to fixture data."
        )

    return payload


def _resolve_xiaohongshu_profile_target(identifier: str) -> tuple[str, str]:
    normalized = identifier.strip()
    if not normalized:
        raise LiveCollectError("小红书账号标识不能为空。")

    if normalized.startswith(("http://", "https://")):
        profile_id = _resolve_xiaohongshu_profile_id_from_url(normalized)
        return profile_id, _build_profile_url("xiaohongshu", profile_id)

    if re.fullmatch(r"[0-9a-f]{24}", normalized):
        return normalized, _build_profile_url("xiaohongshu", normalized)

    if normalized.isdigit():
        profile_id = _search_xiaohongshu_profile_id_by_red_id(normalized)
        return profile_id, _build_profile_url("xiaohongshu", profile_id)

    return normalized, _build_profile_url("xiaohongshu", normalized)


def _resolve_xiaohongshu_profile_id_from_url(url: str) -> str:
    direct_profile_id = _extract_xiaohongshu_profile_id(url)
    if direct_profile_id:
        return direct_profile_id

    html, final_url = _fetch_profile_page(url, _build_xiaohongshu_headers())
    resolved_profile_id = _extract_xiaohongshu_profile_id(final_url) or _extract_xiaohongshu_profile_id(html)
    if resolved_profile_id:
        return resolved_profile_id

    raise LiveCollectError("无法从小红书链接中解析账号。请改用主页链接、分享链接，或直接填写小红书号。")


def _extract_xiaohongshu_profile_id(value: str) -> str | None:
    if not value:
        return None

    patterns = [
        r"/user/profile/([0-9a-f]{24})",
        r'"userId":"([0-9a-f]{24})"',
        r'"user_id":"([0-9a-f]{24})"',
        r'"external_id":"([0-9a-f]{24})"',
    ]
    for pattern in patterns:
        match = re.search(pattern, value)
        if match:
            return match.group(1)
    return None


def _search_xiaohongshu_profile_id_by_red_id(red_id: str) -> str:
    try:
        from playwright.sync_api import Error as PlaywrightError
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise LiveCollectError(
            "当前环境还没有安装 Playwright，暂时无法通过小红书号自动解析账号。"
            " 请先安装依赖，或改用主页链接 / 分享链接。"
        ) from exc

    chrome_path = _find_local_chrome_executable()
    if chrome_path is None:
        raise LiveCollectError("没有找到本机 Chrome，可改用主页链接 / 分享链接，或安装 Chromium 后重试。")

    search_url = f"https://www.xiaohongshu.com/search_result?keyword={quote(red_id)}&source=web_explore_feed"
    cookie_header = _build_xiaohongshu_headers().get("Cookie", "")
    user_agent = _build_xiaohongshu_headers()["User-Agent"]

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                executable_path=str(chrome_path),
                headless=True,
            )
            context = browser.new_context(
                user_agent=user_agent,
                locale="zh-CN",
            )
            cookies = _parse_cookie_header(cookie_header)
            if cookies:
                context.add_cookies(cookies)
            page = context.new_page()
            page.goto(search_url, wait_until="load", timeout=20_000)
            page.wait_for_timeout(3_000)
            profile_id = page.evaluate(
                """
                (targetRedId) => {
                  const anchors = Array.from(document.querySelectorAll('a[href*="/user/profile/"]'));
                  for (const anchor of anchors) {
                    const href = anchor.getAttribute('href') || '';
                    const text = (anchor.textContent || '').replace(/\\s+/g, '');
                    if (!text.includes(`小红书号：${targetRedId}`)) {
                      continue;
                    }
                    const match = href.match(/\\/user\\/profile\\/([0-9a-f]{24})/);
                    if (match) {
                      return match[1];
                    }
                  }
                  return null;
                }
                """,
                red_id,
            )
            context.close()
            browser.close()
    except PlaywrightError as exc:
        raise LiveCollectError(f"通过小红书号解析账号失败：{exc}") from exc

    if profile_id:
        return profile_id

    raise LiveCollectError("没有在小红书搜索结果中找到对应账号。请确认小红书号正确，或改用主页链接 / 分享链接。")


def _find_local_chrome_executable() -> Path | None:
    candidates = [
        Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
        Path.home() / "Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


def _parse_cookie_header(cookie_header: str) -> list[dict]:
    cookies: list[dict] = []
    for item in cookie_header.split(";"):
        name, separator, value = item.strip().partition("=")
        if not separator or not name:
            continue
        cookies.append(
            {
                "name": name,
                "value": value,
                "domain": ".xiaohongshu.com",
                "path": "/",
            }
        )
    return cookies


def _build_xiaohongshu_headers() -> dict[str, str]:
    settings = Settings()
    headers = {
        "User-Agent": (
            settings.xiaohongshu_user_agent
            or "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Referer": "https://www.xiaohongshu.com/",
    }
    cookie = (settings.xiaohongshu_cookie or "").strip()
    if cookie:
        headers["Cookie"] = cookie
    return headers


def _fetch_profile_page(url: str, headers: dict[str, str]) -> tuple[str, str]:
    request = Request(url, headers=headers)
    try:
        with urlopen(request, timeout=20) as response:
            html = response.read().decode("utf-8", errors="ignore")
            final_url = response.geturl()
            return html, final_url
    except HTTPError as exc:
        raise LiveCollectError(f"Profile request failed with HTTP {exc.code}.") from exc
    except URLError as exc:
        raise LiveCollectError(f"Profile request failed: {exc.reason}") from exc


def _extract_initial_state(html: str) -> dict | None:
    match = re.search(r"<script>window\.__INITIAL_STATE__=(.*?)</script>", html, re.DOTALL)
    if not match:
        return None

    raw_state = re.sub(r":undefined([,}])", r":null\1", match.group(1))
    try:
        return json.loads(raw_state)
    except json.JSONDecodeError:
        return None


def _normalize_xiaohongshu_payload(
    external_id: str,
    final_url: str,
    html: str,
    state: dict | None,
) -> dict:
    nickname = _extract_xiaohongshu_title(html) or external_id
    followers = _extract_xiaohongshu_followers(html)
    notes = _extract_xiaohongshu_notes(state, external_id)
    creator_id = _extract_xiaohongshu_user_id(state) or external_id

    if notes:
        note_user = notes[0].get("_user_nickname")
        if note_user:
            nickname = note_user

    payload = {
        "platform": "xiaohongshu",
        "creator_id": creator_id,
        "profile_url": final_url,
        "creator": {
            "external_id": creator_id,
            "display_name": nickname,
            "handle": creator_id,
            "followers": followers,
        },
        "notes": [
            {
                "external_id": note["external_id"],
                "title": note["title"],
                "like_count": note["like_count"],
            }
            for note in notes
        ],
    }
    return payload


def _extract_xiaohongshu_title(html: str) -> str | None:
    match = re.search(r"<title>(.*?) - 小红书</title>", html)
    if not match:
        return None
    return unescape(match.group(1)).strip() or None


def _extract_xiaohongshu_followers(html: str) -> int | None:
    match = re.search(r'content=".*?在「小红书」上有([^，"]+)位粉丝', html)
    if not match:
        return None
    return _parse_chinese_count(match.group(1))


def _extract_xiaohongshu_user_id(state: dict | None) -> str | None:
    if not state:
        return None
    notes_groups = ((state.get("user") or {}).get("notes")) or []
    for group in notes_groups:
        for item in group:
            user = (item.get("noteCard") or {}).get("user") or {}
            user_id = user.get("userId")
            if user_id:
                return str(user_id)
    return None


def _extract_xiaohongshu_notes(state: dict | None, external_id: str) -> list[dict]:
    if not state:
        return []

    notes_groups = ((state.get("user") or {}).get("notes")) or []
    for group in notes_groups:
        if not group:
            continue
        items = []
        for index, item in enumerate(group, start=1):
            card = item.get("noteCard") or {}
            user = card.get("user") or {}
            items.append(
                {
                    "external_id": str(card.get("noteId") or f"{external_id}-note-{index}"),
                    "title": card.get("displayTitle") or "",
                    "like_count": _parse_chinese_count((card.get("interactInfo") or {}).get("likedCount")),
                    "_user_nickname": user.get("nickname") or user.get("nickName"),
                }
            )
        return items
    return []


def _normalize_yt_dlp_payload(platform: str, external_id: str, url: str, raw: dict) -> dict:
    creator_id = str(raw.get("channel_id") or raw.get("uploader_id") or raw.get("id") or external_id)
    creator = {
        "external_id": creator_id,
        "display_name": raw.get("channel") or raw.get("uploader") or creator_id,
        "handle": raw.get("uploader_id") or raw.get("channel_id") or creator_id,
        "followers": _to_int(raw.get("channel_follower_count") or raw.get("followers")),
    }
    entries = raw.get("entries") or []
    items = [_build_youtube_item(entry, creator_id, index) for index, entry in enumerate(entries, start=1)]

    # Flat-playlist lists a channel's videos cheaply but omits per-video
    # engagement (view/like/comment are None on YouTube). Enrich the items with
    # a non-flat per-video fetch so scoring has real metrics. Only enrich when
    # we're on the youtube path AND at least one item is metric-less; douyin's
    # flat payload already carries like_count so we skip the extra calls there.
    if platform == "youtube" and any(_item_needs_enrichment(item) for item in items):
        video_ids = [item["external_id"] for item in items if _item_needs_enrichment(item)]
        details = _fetch_video_details(video_ids)
        if details:
            items = [_enrich_youtube_item(item, details.get(item["external_id"])) for item in items]

    payload = {
        "platform": platform,
        "profile_url": raw.get("webpage_url") or raw.get("original_url") or url,
        "creator": creator,
        # normalize_creator_record reads top-level ``creator_id`` (falls back to
        # creator.external_id), so set it for every platform — not just xiaohongshu.
        "creator_id": creator_id,
    }
    if platform == "douyin":
        payload["posts"] = items
    elif platform == "xiaohongshu":
        payload["notes"] = items
    elif platform == "youtube":
        payload["videos"] = items
    else:
        raise LiveCollectError(f"Unsupported normalized platform: {platform}")

    return payload


def _build_youtube_item(entry: dict, creator_id: str, index: int) -> dict:
    """Build one normalized item dict from a (flat or enriched) yt-dlp entry."""
    return {
        "external_id": str(entry.get("id") or entry.get("display_id") or entry.get("url") or f"{creator_id}-{index}"),
        "title": entry.get("title") or "",
        "like_count": _to_int(entry.get("like_count") or entry.get("view_count") or entry.get("repost_count")),
        # normalization reads ``play_count`` (douyin-shaped key) into the
        # view_count metric, so map yt-dlp's view_count onto it.
        "play_count": _to_int(entry.get("view_count")),
        "comment_count": _to_int(entry.get("comment_count")),
        # yt-dlp's flat-playlist entries carry a thumbnail (or a thumbnails[]
        # list) — surface it so the cover-paradigm agent has an image to fetch.
        "cover_url": entry.get("thumbnail")
        or ((entry.get("thumbnails") or [{}])[0].get("url") if entry.get("thumbnails") else None),
        # YouTube entries expose hashtags via tags / hashtags / text_extra;
        # pull them through as topic_tags so the content-decision evidence
        # loader has real topic signals without re-reading the raw payload.
        "topic_tags": _extract_youtube_tags(entry),
    }


def _item_needs_enrichment(item: dict) -> bool:
    """A flat-playlist item lacks engagement — flag it for per-video enrichment."""
    return item.get("play_count") is None and item.get("like_count") is None


def _enrich_youtube_item(item: dict, detail: dict | None) -> dict:
    """Overlay a non-flat per-video fetch onto a flat-playlist item.

    ``detail`` is the dict yt-dlp returned for ``watch?v=<id>`` (view/like/
    comment/tags/cover present). Missing fields keep the flat value. If
    ``detail`` is None (the per-video fetch failed), the item is unchanged.
    """
    if not isinstance(detail, dict) or not detail:
        return item
    enriched = dict(item)
    view_count = _to_int(detail.get("view_count"))
    if view_count is not None:
        # like_count fell back to view_count in flat mode; with real data, set
        # them independently so benchmark_performance weights correctly.
        enriched["play_count"] = view_count
    like_count = _to_int(detail.get("like_count"))
    if like_count is not None:
        enriched["like_count"] = like_count
    comment_count = _to_int(detail.get("comment_count"))
    if comment_count is not None:
        enriched["comment_count"] = comment_count
    # Non-flat returns a higher-res thumbnail (maxresdefault) — prefer it.
    cover = detail.get("thumbnail") or (
        (detail.get("thumbnails") or [{}])[0].get("url") if detail.get("thumbnails") else None
    )
    if cover:
        enriched["cover_url"] = cover
    tags = _extract_youtube_tags(detail)
    if tags:
        enriched["topic_tags"] = tags
    return enriched


def _extract_youtube_tags(entry: dict) -> list[str]:
    """Pull hashtag-style topic tags out of a yt-dlp flat-playlist entry.

    yt-dlp surfaces them under several keys depending on extractor version
    (``tags``, ``hashtags``, or ``text_extra`` mirroring the douyin shape).
    Returns the first non-empty list found, else [].
    """
    for key in ("tags", "hashtags"):
        value = entry.get(key)
        if isinstance(value, list) and value:
            return [str(tag).strip().lstrip("#") for tag in value if str(tag).strip()]
    text_extra = entry.get("text_extra")
    if isinstance(text_extra, list) and text_extra:
        tags = [
            str(item.get("hashtag_name") or item.get("text") or "").strip().lstrip("#")
            for item in text_extra
            if isinstance(item, dict)
        ]
        return [tag for tag in tags if tag]
    return []


def _to_int(value) -> int | None:
    if value in (None, ""):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _parse_chinese_count(value) -> int | None:
    if value in (None, ""):
        return None
    text = str(value).strip().replace("+", "")
    if not text:
        return None

    multiplier = 1
    if text.endswith("万"):
        multiplier = 10_000
        text = text[:-1]
    elif text.endswith("亿"):
        multiplier = 100_000_000
        text = text[:-1]

    try:
        return int(float(text) * multiplier)
    except ValueError:
        return None
