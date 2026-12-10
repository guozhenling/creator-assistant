"""Multimodal paradigm aggregation (Task 4).

Aggregates persisted ContentMultimodalAnalysis rows into a creator-level
profile of recurring cover compositions, opening patterns, audio tempos, and
generation-prompt patterns. Used by the paradigm orchestrator after hook/cover/
title analyses; pure function of the rows.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable


def analyze_multimodal_paradigm(rows: Iterable) -> dict:
    """Aggregate common multimodal patterns across a creator's content analyses."""
    cover_compositions: Counter[str] = Counter()
    opening_patterns: Counter[str] = Counter()
    audio_tempos: Counter[str] = Counter()
    character_patterns: Counter[str] = Counter()
    generation_prompt_patterns: Counter[str] = Counter()

    row_list = list(rows)
    for row in row_list:
        cover = getattr(row, "cover_style_json", None) or {}
        video = getattr(row, "video_structure_json", None) or {}
        audio = getattr(row, "audio_style_json", None) or {}
        assets = getattr(row, "generation_assets_json", None) or {}
        if cover.get("composition"):
            cover_compositions[str(cover["composition"])] += 1
        if video.get("opening_3s"):
            opening_patterns[str(video["opening_3s"])] += 1
        if audio.get("tempo"):
            audio_tempos[str(audio["tempo"])] += 1
        if assets.get("character_prompt"):
            character_patterns[str(assets["character_prompt"])] += 1
        if assets.get("video_generation_prompt"):
            generation_prompt_patterns[str(assets["video_generation_prompt"])] += 1

    return {
        "cover_compositions": cover_compositions.most_common(5),
        "opening_patterns": opening_patterns.most_common(5),
        "audio_tempos": audio_tempos.most_common(5),
        "character_patterns": character_patterns.most_common(5),
        "generation_prompt_patterns": generation_prompt_patterns.most_common(5),
        "sample_size": len(row_list),
    }
