from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any


class ArtifactType(str, Enum):
    CONTACT = "contact"
    SMS = "sms"
    CALL = "call"
    CALENDAR = "calendar"
    FILE = "file"
    GENERIC = "generic"


@dataclass(slots=True)
class Artifact:
    artifact_type: ArtifactType
    source_path: str
    source_format: str
    title: str
    timestamp: str | None = None
    content: str | None = None
    attributes: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["artifact_type"] = self.artifact_type.value
        return data


@dataclass(slots=True)
class FileInventoryEntry:
    path: str
    size_bytes: int
    sha256: str
    detected_format: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class CaseResult:
    case_name: str
    source_root: str
    inventory: list[FileInventoryEntry] = field(default_factory=list)
    artifacts: list[Artifact] = field(default_factory=list)
    summary: dict[str, Any] = field(default_factory=dict)

    @property
    def source_root_path(self) -> Path:
        return Path(self.source_root)

    def to_dict(self) -> dict[str, Any]:
        return {
            "case_name": self.case_name,
            "source_root": self.source_root,
            "inventory": [entry.to_dict() for entry in self.inventory],
            "artifacts": [artifact.to_dict() for artifact in self.artifacts],
            "summary": dict(self.summary),
        }
