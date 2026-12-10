from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from creator_assistant.schemas.common import RawRecord


@dataclass
class CollectorResult:
    records: list[RawRecord]
    warnings: list[str] = field(default_factory=list)


class PlatformCollector(ABC):
    @property
    @abstractmethod
    def platform_name(self) -> str:
        """Return the platform identifier handled by this collector."""

    @abstractmethod
    def collect_creator_bundle(self, external_id: str) -> CollectorResult:
        """Collect raw creator records for a single platform-specific id."""
