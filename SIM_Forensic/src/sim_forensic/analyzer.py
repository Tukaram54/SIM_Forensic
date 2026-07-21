from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

from .models import Artifact, ArtifactType, CaseResult


def analyze_case(case: CaseResult) -> CaseResult:
    artifact_counts = Counter(artifact.artifact_type.value for artifact in case.artifacts)
    format_counts = Counter(entry.detected_format for entry in case.inventory)
    total_bytes = sum(entry.size_bytes for entry in case.inventory)

    timeline = _build_timeline(case.artifacts)
    top_sources = _top_sources(case.artifacts)

    case.summary = {
        "case_name": case.case_name,
        "source_root": case.source_root,
        "file_count": len(case.inventory),
        "artifact_count": len(case.artifacts),
        "total_bytes": total_bytes,
        "artifact_types": dict(artifact_counts),
        "format_counts": dict(format_counts),
        "timeline": timeline,
        "top_sources": top_sources,
    }
    return case


def _build_timeline(artifacts: list[Artifact]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for artifact in artifacts:
        timestamp = artifact.timestamp
        if not timestamp:
            continue
        parsed = _parse_timestamp(timestamp)
        items.append(
            {
                "timestamp": parsed or timestamp,
                "title": artifact.title,
                "artifact_type": artifact.artifact_type.value,
                "source_path": artifact.source_path,
            }
        )
    return sorted(items, key=lambda item: item["timestamp"])


def _top_sources(artifacts: list[Artifact]) -> list[dict[str, Any]]:
    counts = Counter(Path(artifact.source_path).name for artifact in artifacts)
    return [{"source": source, "count": count} for source, count in counts.most_common(10)]


def _parse_timestamp(value: str) -> str | None:
    candidates = [
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d",
        "%m/%d/%Y %H:%M:%S",
        "%m/%d/%Y",
    ]
    cleaned = value.strip()
    for fmt in candidates:
        try:
            return datetime.strptime(cleaned[: len(fmt.replace('%', '')) + 6], fmt).isoformat(sep=" ")
        except ValueError:
            continue
    return None
