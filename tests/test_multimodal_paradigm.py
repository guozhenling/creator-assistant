"""Tests for multimodal paradigm aggregation (Task 4)."""

from __future__ import annotations

from types import SimpleNamespace

from creator_assistant.agents.paradigm.multimodal_paradigm import analyze_multimodal_paradigm


def test_analyze_multimodal_paradigm_aggregates_common_patterns() -> None:
    rows = [
        SimpleNamespace(
            cover_style_json={"composition": "大字封面"},
            video_structure_json={"opening_3s": "先给结论"},
            audio_style_json={"tempo": "fast"},
            generation_assets_json={
                "character_prompt": "Clean workplace presenter",
                "video_generation_prompt": "Create a 45-second vertical explainer",
            },
        ),
        SimpleNamespace(
            cover_style_json={"composition": "大字封面"},
            video_structure_json={"opening_3s": "先给结论"},
            audio_style_json={"tempo": "fast"},
            generation_assets_json={
                "character_prompt": "Clean workplace presenter",
                "video_generation_prompt": "Create a 45-second vertical explainer",
            },
        ),
    ]

    result = analyze_multimodal_paradigm(rows)

    assert result["cover_compositions"][0] == ("大字封面", 2)
    assert result["opening_patterns"][0] == ("先给结论", 2)
    assert result["character_patterns"][0] == ("Clean workplace presenter", 2)
    assert result["sample_size"] == 2


def test_analyze_multimodal_paradigm_handles_empty_rows() -> None:
    result = analyze_multimodal_paradigm([])

    assert result["cover_compositions"] == []
    assert result["sample_size"] == 0
