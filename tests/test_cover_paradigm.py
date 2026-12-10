"""Tests for cover paradigm (local PIL features). Uses a synthetic in-memory image
as the fetcher, no real network."""

import io

from PIL import Image

from creator_assistant.agents.paradigm.cover_paradigm import (
    CoverFeatures,
    aggregate_cover_paradigm,
    analyze_cover,
    analyze_covers,
)


def _png_bytes(color: tuple[int, int, int], size=(200, 300)) -> bytes:
    img = Image.new("RGB", size, color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _fetcher_factory(color=(200, 50, 50), size=(200, 300)):
    def fetcher(url, *, timeout=15.0):
        return _png_bytes(color, size)

    return fetcher


def test_analyze_cover_extracts_features() -> None:
    fetcher = _fetcher_factory(color=(220, 30, 30), size=(300, 400))
    f = analyze_cover("https://x/cover.jpeg", "aweme_1", fetcher=fetcher)
    assert f.error is None
    assert f.aspect_ratio == 0.75  # 300/400
    assert f.dominant_color is not None
    assert f.dominant_color.startswith("#")
    assert 0 <= f.brightness <= 255
    assert 0 <= f.saturation <= 1


def test_analyze_cover_handles_missing_url() -> None:
    f = analyze_cover("", "aweme_2", fetcher=lambda *a, **k: b"")
    assert f.error == "no cover_url"


def test_analyze_cover_handles_fetch_failure() -> None:
    def bad_fetcher(url, *, timeout=15.0):
        raise RuntimeError("network down")

    f = analyze_cover("https://x/bad.jpeg", "aweme_3", fetcher=bad_fetcher)
    assert f.error is not None
    assert "fetch/decode failed" in f.error


def test_analyze_covers_resolves_cover_from_item_and_video_details() -> None:
    fetcher = _fetcher_factory()
    items = [
        {"content_id": "c1", "cover_url": "https://x/1.jpeg"},
        {"content_id": "c2", "video_details": {"cover_url": "https://x/2.jpeg"}},
        {"content_id": "c3", "title": "no cover"},  # no cover
    ]
    feats = analyze_covers(items, fetcher=fetcher)
    assert len(feats) == 3
    assert feats[0].error is None
    assert feats[1].error is None
    assert feats[2].error == "no cover_url"


def test_aggregate_cover_paradigm_profiles_creator() -> None:
    feats = [
        CoverFeatures(content_id="c1", aspect_ratio=0.75, dominant_color="#ff0000", brightness=120.0, saturation=0.8),
        CoverFeatures(content_id="c2", aspect_ratio=0.75, dominant_color="#ff0000", brightness=130.0, saturation=0.7),
        CoverFeatures(content_id="c3", aspect_ratio=0.75, dominant_color="#00ff00", brightness=110.0, saturation=0.6),
        CoverFeatures(content_id="c4", error="fetch/decode failed: RuntimeError"),
    ]
    profile = aggregate_cover_paradigm(feats)
    assert profile["total"] == 4
    assert profile["analyzed"] == 3
    assert profile["aspect_ratio"]["mean"] == 0.75
    assert profile["color"]["top"] == "#ff0000"  # appears twice
    assert profile["color"]["top_share"] == round(2 / 3, 3)
    assert profile["brightness"]["mean"] == 120.0
    assert "note" in profile  # v1 marker


def test_aggregate_cover_paradigm_all_failed() -> None:
    feats = [CoverFeatures(content_id="c1", error="no cover_url")]
    profile = aggregate_cover_paradigm(feats)
    assert profile["analyzed"] == 0
    assert "error" in profile
