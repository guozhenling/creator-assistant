"""封面范式（local PIL image features, no VLM）.

Downloads each content item's ``cover_url`` and computes low-level image features:
- aspect_ratio:  width / height (抖音封面常为竖版 ~0.75)
- dominant_color: 最常见色块 hex（账号封面主色调，用于风格一致性分析）
- brightness:    平均明度 0-255
- saturation:    平均饱和度 0-1

text_density / has_face / face_count / ocr_text 预留（paddleocr / mediapipe 接入后填充），
当前为 None。下载失败的项目返回 None 字段，不抛异常（封面 URL 可过期/被墙）。

创作者级聚合 ``aggregate_cover_paradigm`` 给出该账号封面范式画像：统一宽高比、
主色调集中度（是否固定调色）、明度/饱和度区间。
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
import colorsys
from dataclasses import dataclass
import io

import httpx
from PIL import Image


@dataclass
class CoverFeatures:
    content_id: str
    aspect_ratio: float | None = None
    dominant_color: str | None = None
    brightness: float | None = None
    saturation: float | None = None
    text_density: float | None = None  # reserved (paddleocr)
    has_face: bool | None = None  # reserved (mediapipe)
    face_count: int | None = None  # reserved (mediapipe)
    ocr_text: str | None = None  # reserved (paddleocr)
    error: str | None = None


def _fetch_image_bytes(url: str, *, timeout: float = 15.0) -> bytes:
    """Fetch cover bytes. Raises on HTTP error; caller treats as missing cover."""
    # Cover CDN URLs often carry query signatures; a plain GET with a UA works.
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
        ),
        "Referer": "https://www.douyin.com/",
    }
    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        resp = client.get(url, headers=headers)
        resp.raise_for_status()
        return resp.content


def _quantize_color(rgb: tuple[int, int, int], buckets: int = 6) -> str:
    """Bucket RGB into coarse groups to find a stable dominant color hex."""
    r, g, b = rgb
    step = 256 // buckets
    qr = min((r // step) * step + step // 2, 255)
    qg = min((g // step) * step + step // 2, 255)
    qb = min((b // step) * step + step // 2, 255)
    return f"#{qr:02x}{qg:02x}{qb:02x}"


def analyze_cover(cover_url: str, content_id: str, *, fetcher=_fetch_image_bytes) -> CoverFeatures:
    """Compute PIL features for one cover. Never raises — returns CoverFeatures.error on failure."""
    if not cover_url:
        return CoverFeatures(content_id=content_id, error="no cover_url")
    try:
        raw = fetcher(cover_url)
        img = Image.open(io.BytesIO(raw)).convert("RGB")
    except Exception as exc:  # noqa: BLE001 — network/decode failures are expected, non-fatal
        return CoverFeatures(content_id=content_id, error=f"fetch/decode failed: {type(exc).__name__}")

    w, h = img.size
    aspect_ratio = round(w / h, 3) if h else None

    # Downscale for speed; features are aggregate, not pixel-precise.
    small = img.resize((64, 64)) if w > 64 or h > 64 else img
    # getdata() is deprecated in Pillow 14 (2027-10); get_flattened_data is the
    # replacement. Today both yield a sequence of (r,g,b) tuples; a future breaking
    # change may return flat channel bytes, so handle that too.
    get_pixels = getattr(small, "get_flattened_data", None) or small.getdata
    flat = list(get_pixels())
    if flat and isinstance(flat[0], int):
        # flat sequence of channel bytes → group into RGB triples
        pixels = [tuple(flat[i : i + 3]) for i in range(0, len(flat) - 2, 3)]
    else:
        pixels = flat

    color_counter: Counter[str] = Counter()
    brightness_sum = 0.0
    saturation_sum = 0.0
    for r, g, b in pixels:
        color_counter[_quantize_color((r, g, b))] += 1
        brightness_sum += (r + g + b) / 3.0
        h_, _l_, s_ = colorsys.rgb_to_hls(r / 255.0, g / 255.0, b / 255.0)
        saturation_sum += s_

    n = len(pixels) or 1
    return CoverFeatures(
        content_id=content_id,
        aspect_ratio=aspect_ratio,
        dominant_color=color_counter.most_common(1)[0][0] if color_counter else None,
        brightness=round(brightness_sum / n, 1),
        saturation=round(saturation_sum / n, 3),
    )


def analyze_covers(
    items: list[dict],
    *,
    fetcher=_fetch_image_bytes,
) -> list[CoverFeatures]:
    """Analyze covers for a list of normalized content item dicts (need content_id + cover_url)."""
    out: list[CoverFeatures] = []
    for it in items:
        cover_url = _resolve_cover_url(it)
        out.append(analyze_cover(cover_url, str(it.get("content_id") or ""), fetcher=fetcher))
    return out


def _resolve_cover_url(item: dict) -> str:
    """抖音 normalized item 不直接带 cover_url（normalize 没透传该字段，见 normalization.py）。
    但范式流水线拿到的是 orchestrator 内 ``normalized_content_items``（asdict 后的 dict），
    其 ``video_details`` 也不含 cover（_extract_video_details 只收 video_url/scenes/speech_text）。
    所以封面范式需要从原始 payload post 透传——此处容错取 item.cover_url / video_details.cover_url，
    真正的透传在 paradigm_orchestrator 里从 payload 直取 post.cover_url 补到 item 上。"""
    if item.get("cover_url"):
        return str(item["cover_url"])
    vd = item.get("video_details") or {}
    if isinstance(vd, dict) and vd.get("cover_url"):
        return str(vd["cover_url"])
    return ""


def aggregate_cover_paradigm(features: Iterable[CoverFeatures]) -> dict:
    """Aggregate per-content features into a creator-level cover paradigm profile."""
    feats = [f for f in features if f.error is None]
    total = len(list(features))
    ok = len(feats)
    if ok == 0:
        return {
            "note": "封面范式（v1，本地 PIL 特征；VLM 增强待接入）",
            "total": total,
            "analyzed": 0,
            "error": "no covers analyzed successfully",
        }

    aspects = [f.aspect_ratio for f in feats if f.aspect_ratio is not None]
    colors = [f.dominant_color for f in feats if f.dominant_color]
    brights = [f.brightness for f in feats if f.brightness is not None]
    sats = [f.saturation for f in feats if f.saturation is not None]

    color_counter = Counter(colors)
    top_color, top_color_count = color_counter.most_common(1)[0] if color_counter else (None, 0)

    return {
        "note": "封面范式（v1，本地 PIL 特征；VLM 增强待接入）",
        "total": total,
        "analyzed": ok,
        "aspect_ratio": {
            "mean": round(_mean(aspects), 3) if aspects else None,
            "min": round(min(aspects), 3) if aspects else None,
            "max": round(max(aspects), 3) if aspects else None,
            "note": "竖版视频封面 ~0.75 (9:16)，方版 ~1.0",
        },
        "color": {
            "top": top_color,
            "top_share": round(top_color_count / ok, 3) if ok else None,
            "distinct": len(color_counter),
            "note": "top_share 高 = 调色统一",
        },
        "brightness": {
            "mean": round(_mean(brights), 1) if brights else None,
            "min": round(min(brights), 1) if brights else None,
            "max": round(max(brights), 1) if brights else None,
        },
        "saturation": {
            "mean": round(_mean(sats), 3) if sats else None,
            "min": round(min(sats), 3) if sats else None,
            "max": round(max(sats), 3) if sats else None,
        },
        "reserved": {
            "text_density": "paddleocr 未接入",
            "has_face": "mediapipe 未接入",
        },
    }


def _mean(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0
