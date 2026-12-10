import json
from pathlib import Path
import re
from typing import Any, get_type_hints

from creator_assistant.schemas.common import RawRecord
from creator_assistant.storage.raw_archive import archive_raw_payload


def test_archive_raw_payload_writes_json(tmp_path: Path):
    payload = {"creator_id": "abc"}
    target = archive_raw_payload(
        base_dir=tmp_path,
        platform="douyin",
        job_name="daily",
        payload=payload,
    )

    assert target.exists()
    assert target.suffix == ".json"
    assert target.parent == tmp_path / "douyin" / "daily"
    assert re.fullmatch(r"\d{8}T\d{6}Z\.json", target.name)
    assert json.loads(target.read_text()) == payload


def test_raw_record_payload_uses_explicit_dict_annotation():
    assert get_type_hints(RawRecord)["payload"] == dict[str, Any]


def test_archive_raw_payload_uses_explicit_dict_annotation():
    assert get_type_hints(archive_raw_payload)["payload"] == dict[str, Any]
