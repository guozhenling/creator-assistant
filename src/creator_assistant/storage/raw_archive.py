from datetime import UTC, datetime
import json
from pathlib import Path
from typing import Any


def archive_raw_payload(base_dir: Path, platform: str, job_name: str, payload: dict[str, Any]) -> Path:
    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    target_dir = base_dir / platform / job_name
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f"{timestamp}.json"
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2))
    return target
