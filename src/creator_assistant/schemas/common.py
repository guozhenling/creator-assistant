from datetime import datetime
from typing import Any

from pydantic import BaseModel


class RawRecord(BaseModel):
    platform: str
    record_type: str
    external_id: str
    payload: dict[str, Any]
    collected_at: datetime
