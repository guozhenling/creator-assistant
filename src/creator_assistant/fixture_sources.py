from copy import deepcopy
import json
from pathlib import Path


class FixtureSourceRegistry:
    def __init__(self, fixtures_dir: Path | None = None):
        self.fixtures_dir = fixtures_dir or (Path(__file__).resolve().parents[2] / "tests" / "fixtures")
        self.fixture_map = {
            ("douyin", "creator-1"): "douyin_creator.json",
            ("douyin", "creator-2"): "douyin_creator.json",
            ("xiaohongshu", "creator-1"): "xiaohongshu_creator.json",
            ("xiaohongshu", "creator-2"): "xiaohongshu_creator.json",
            ("youtube", "creator-1"): "youtube_creator.json",
            ("youtube", "creator-2"): "youtube_creator.json",
        }

    def load_payload(self, platform: str, creator_id: str) -> dict:
        fixture_name = self.fixture_map.get((platform, creator_id))
        if fixture_name is None:
            fixture_name = self.fixture_map.get((platform, "creator-1"))
            if fixture_name is None:
                raise KeyError((platform, creator_id))

        payload = json.loads((self.fixtures_dir / fixture_name).read_text())
        return self._customize_payload(platform, creator_id, payload)

    @staticmethod
    def _customize_payload(platform: str, creator_id: str, payload: dict) -> dict:
        customized = deepcopy(payload)
        creator = customized.setdefault("creator", {})
        creator["external_id"] = creator_id
        creator["display_name"] = creator.get("display_name") or creator_id
        creator["handle"] = creator.get("handle") or creator_id

        if platform == "douyin":
            for index, post in enumerate(customized.get("posts", []), start=1):
                post["external_id"] = f"{creator_id}-post-{index}"
        elif platform == "xiaohongshu":
            customized["creator_id"] = creator_id
            for index, note in enumerate(customized.get("notes", []), start=1):
                note["external_id"] = f"{creator_id}-note-{index}"
        elif platform == "youtube":
            for index, video in enumerate(customized.get("videos", []), start=1):
                video["external_id"] = f"{creator_id}-video-{index}"

        return customized
