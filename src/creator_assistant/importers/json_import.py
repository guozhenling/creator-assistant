"""Load external JSON payloads into the per-platform payload dict the orchestrator consumes.

Douyin payloads additionally pass through ``validate_douyin_payload`` which checks
required fields and coerces string-typed numbers (common in scraped data) to ints.
Validation errors raise ``ValueError`` with Chinese messages referencing the schema
spec; the import route maps these to HTTP 400.
"""

import json
from pathlib import Path
from typing import Any


def load_payloads_by_platform(path: Path) -> dict[str, list[dict]]:
    payload = json.loads(path.read_text(encoding="utf-8"))

    grouped: dict[str, list[dict]]
    if isinstance(payload, dict):
        grouped = {str(platform): list(items) for platform, items in payload.items()}
    elif isinstance(payload, list):
        grouped = {}
        for item in payload:
            platform = item.get("platform")
            if not platform:
                raise ValueError("Each imported record must include a platform field.")
            grouped.setdefault(str(platform), []).append(item)
    else:
        raise ValueError("Import JSON must be either an object keyed by platform or a list of records.")

    for platform, payloads in grouped.items():
        if platform == "douyin":
            for payload in payloads:
                validate_douyin_payload(payload)

    return grouped


# Numeric fields that scraped data frequently emits as strings (e.g. "3421").
_DOUYIN_INT_FIELDS = (
    "like_count",
    "comment_count",
    "share_count",
    "collect_count",
    "play_count",
    "duration",
)


def validate_douyin_payload(payload: dict[str, Any]) -> None:
    """Validate and normalize a single Douyin creator payload in place.

    Raises ValueError with a Chinese message on validation failure.
    See docs/superpowers/specs/2026-07-03-douyin-data-import-design.md §5.
    """
    if not isinstance(payload, dict):
        raise ValueError("抖音 payload 必须是一个对象。")

    creator = payload.get("creator")
    if not isinstance(creator, dict) or not creator:
        raise ValueError("payload 必须包含 creator 对象（参见 spec §5.2）。")
    if not creator.get("external_id"):
        raise ValueError("payload 必须包含 creator.external_id（抖音 sec_uid）。")
    if not creator.get("display_name"):
        raise ValueError("payload 必须包含 creator.display_name。")

    if creator.get("followers") is not None:
        creator["followers"] = _coerce_int(creator["followers"], "creator.followers")

    posts = payload.get("posts", [])
    if not isinstance(posts, list):
        raise ValueError("payload.posts 必须是数组。")

    for index, post in enumerate(posts, start=1):
        if not isinstance(post, dict):
            raise ValueError(f"第 {index} 条 post 必须是对象。")
        if not post.get("external_id"):
            raise ValueError(f"第 {index} 条 post 必须包含 external_id（aweme_id）。")
        if not post.get("title"):
            raise ValueError(f"第 {index} 条 post 必须包含 title。")
        for field in _DOUYIN_INT_FIELDS:
            if field in post and post[field] is not None:
                post[field] = _coerce_int(post[field], f"post[{index}].{field}")


def _coerce_int(value: Any, field_name: str) -> int | None:
    """Coerce a value to int, tolerating strings like '3421' and '1.2万'.
    Returns None for empty/None. Raises ValueError on unparseable input."""
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return int(value)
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
    except (TypeError, ValueError) as exc:
        raise ValueError(f"字段 {field_name} 无法转为数字：{value!r}") from exc
