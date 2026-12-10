import json
from pathlib import Path

import pytest

from creator_assistant.importers.json_import import load_payloads_by_platform


def test_load_payloads_by_platform_supports_mapping_shape(tmp_path: Path) -> None:
    import_path = tmp_path / "payloads.json"
    import_path.write_text(
        json.dumps(
            {
                "douyin": [{"platform": "douyin", "creator": {"external_id": "a", "display_name": "A"}, "posts": []}],
                "xiaohongshu": [{"platform": "xiaohongshu", "creator_id": "b", "notes": []}],
                "youtube": [
                    {
                        "platform": "youtube",
                        "creator": {"external_id": "UCc", "display_name": "C"},
                        "videos": [],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    payloads = load_payloads_by_platform(import_path)

    assert set(payloads) == {"douyin", "xiaohongshu", "youtube"}
    assert len(payloads["douyin"]) == 1
    assert len(payloads["youtube"]) == 1


def test_load_payloads_by_platform_supports_list_shape(tmp_path: Path) -> None:
    import_path = tmp_path / "payloads.json"
    import_path.write_text(
        json.dumps(
            [
                {"platform": "douyin", "creator": {"external_id": "a", "display_name": "A"}, "posts": []},
                {"platform": "douyin", "creator": {"external_id": "b", "display_name": "B"}, "posts": []},
            ]
        ),
        encoding="utf-8",
    )

    payloads = load_payloads_by_platform(import_path)

    assert list(payloads) == ["douyin"]
    assert len(payloads["douyin"]) == 2


def test_load_payloads_by_platform_rejects_missing_platform(tmp_path: Path) -> None:
    import_path = tmp_path / "payloads.json"
    import_path.write_text(json.dumps([{"creator": {"external_id": "a"}}]), encoding="utf-8")

    with pytest.raises(ValueError):
        load_payloads_by_platform(import_path)
