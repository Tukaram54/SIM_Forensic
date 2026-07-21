from __future__ import annotations

import csv
import hashlib
import json
import re
import sqlite3
import xml.etree.ElementTree as ET
from dataclasses import replace
from pathlib import Path
from typing import Any, Iterable

from .models import Artifact, ArtifactType, CaseResult, FileInventoryEntry

TEXT_EXTENSIONS = {".json", ".csv", ".xml", ".txt", ".vcf", ".sql", ".sqlite", ".sqlite3", ".db"}

CONTACT_KEYS = {"contact", "contacts", "name", "displayname", "fullname", "number", "phone", "phone_number", "email"}
SMS_KEYS = {"sms", "message", "messages", "body", "text", "sender", "recipient", "from", "to", "address"}
CALL_KEYS = {"call", "calls", "duration", "direction", "number", "phone", "contact", "type", "status"}
CALENDAR_KEYS = {"calendar", "event", "events", "title", "subject", "start", "end", "location"}


def scan_evidence(source_root: Path, case_name: str | None = None) -> CaseResult:
    root = source_root.resolve()
    result = CaseResult(case_name=case_name or root.name or "SIM Case", source_root=str(root))

    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        inventory_entry = _inventory_entry(path)
        result.inventory.append(inventory_entry)
        result.artifacts.extend(_extract_artifacts(path))

    if not result.artifacts:
        result.artifacts.extend(_fallback_artifacts(result.inventory))

    return result


def _inventory_entry(path: Path) -> FileInventoryEntry:
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    return FileInventoryEntry(
        path=str(path),
        size_bytes=len(data),
        sha256=digest,
        detected_format=_detect_format(path),
    )


def _detect_format(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in {".json"}:
        return "json"
    if suffix in {".csv"}:
        return "csv"
    if suffix in {".xml"}:
        return "xml"
    if suffix in {".vcf"}:
        return "vcf"
    if suffix in {".sqlite", ".sqlite3", ".db"}:
        return "sqlite"
    if suffix in {".txt", ".sql"}:
        return "text"
    return "binary"


def _extract_artifacts(path: Path) -> list[Artifact]:
    detected_format = _detect_format(path)
    try:
        if detected_format == "json":
            return _extract_from_json(path)
        if detected_format == "csv":
            return _extract_from_csv(path)
        if detected_format == "xml":
            return _extract_from_xml(path)
        if detected_format == "vcf":
            return _extract_from_vcf(path)
        if detected_format == "sqlite":
            return _extract_from_sqlite(path)
        if detected_format == "text":
            return _extract_from_text(path)
    except Exception as exc:
        return [
            Artifact(
                artifact_type=ArtifactType.GENERIC,
                source_path=str(path),
                source_format=detected_format,
                title=path.name,
                content=f"Extractor error: {exc}",
                attributes={"error": str(exc)},
            )
        ]

    return []


def _extract_from_json(path: Path) -> list[Artifact]:
    payload = json.loads(path.read_text(encoding="utf-8", errors="ignore"))
    records = _coerce_records(payload)
    artifacts: list[Artifact] = []
    for record in records:
        artifact = _artifact_from_mapping(record, path, "json")
        if artifact is not None:
            artifacts.append(artifact)
    return artifacts


def _extract_from_csv(path: Path) -> list[Artifact]:
    artifacts: list[Artifact] = []
    with path.open("r", encoding="utf-8", errors="ignore", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            artifact = _artifact_from_mapping(row, path, "csv")
            if artifact is not None:
                artifacts.append(artifact)
    return artifacts


def _extract_from_xml(path: Path) -> list[Artifact]:
    root = ET.fromstring(path.read_text(encoding="utf-8", errors="ignore"))
    artifacts: list[Artifact] = []
    for element in root.iter():
        record = {"tag": element.tag, **element.attrib}
        text = (element.text or "").strip()
        if text:
            record["text"] = text
        if list(element):
            children = []
            for child in element:
                child_record = {"tag": child.tag, **child.attrib}
                child_text = (child.text or "").strip()
                if child_text:
                    child_record["text"] = child_text
                children.append(child_record)
            record["children"] = children
        artifact = _artifact_from_mapping(record, path, "xml")
        if artifact is not None:
            artifacts.append(artifact)
    return artifacts


def _extract_from_vcf(path: Path) -> list[Artifact]:
    content = path.read_text(encoding="utf-8", errors="ignore")
    artifacts: list[Artifact] = []
    blocks = [block for block in content.split("BEGIN:VCARD") if block.strip()]
    for block in blocks:
        lines = [line.strip() for line in block.splitlines() if line.strip() and not line.startswith("END:VCARD")]
        record: dict[str, Any] = {}
        for line in lines:
            if ":" not in line:
                continue
            key, value = line.split(":", 1)
            key = key.split(";")[0].strip().lower()
            record[key] = value.strip()
        if record:
            artifact = _artifact_from_mapping(record, path, "vcf")
            if artifact is not None:
                artifacts.append(artifact)
    return artifacts


def _extract_from_sqlite(path: Path) -> list[Artifact]:
    artifacts: list[Artifact] = []
    connection = sqlite3.connect(str(path))
    try:
        connection.row_factory = sqlite3.Row
        cursor = connection.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
        for (table_name,) in cursor.fetchall():
            rows = connection.execute(f'SELECT * FROM "{table_name}" LIMIT 250').fetchall()
            for row in rows:
                record = {key: row[key] for key in row.keys()}
                record["table"] = table_name
                artifact = _artifact_from_mapping(record, path, "sqlite")
                if artifact is not None:
                    artifacts.append(artifact)
    finally:
        connection.close()
    return artifacts


def _extract_from_text(path: Path) -> list[Artifact]:
    text = path.read_text(encoding="utf-8", errors="ignore")
    artifacts: list[Artifact] = []

    for match in re.finditer(r"(?im)^(?:name|contact|sender|from|to)\s*[:=]\s*(.+)$", text):
        value = match.group(1).strip()
        artifacts.append(
            Artifact(
                artifact_type=ArtifactType.CONTACT,
                source_path=str(path),
                source_format="text",
                title=value,
                content=value,
                attributes={"line": match.group(0)},
            )
        )

    for match in re.finditer(r"(?im)^(?:sms|message)\s*[:=]\s*(.+)$", text):
        value = match.group(1).strip()
        artifacts.append(
            Artifact(
                artifact_type=ArtifactType.SMS,
                source_path=str(path),
                source_format="text",
                title=value[:80],
                content=value,
                attributes={"line": match.group(0)},
            )
        )

    return artifacts


def _coerce_records(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, dict):
        if any(isinstance(value, list) for value in payload.values()):
            records: list[dict[str, Any]] = []
            for value in payload.values():
                if isinstance(value, list):
                    records.extend(item for item in value if isinstance(item, dict))
            if records:
                return records
        return [payload]
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    return []


def _artifact_from_mapping(record: dict[str, Any], path: Path, source_format: str) -> Artifact | None:
    normalized = {str(key).lower().replace(" ", "_"): value for key, value in record.items()}
    keys = set(normalized)

    if keys & CONTACT_KEYS:
        title = _title_from_record(normalized, ["name", "displayname", "fullname", "contact", "title"])
        number = _first_value(normalized, ["number", "phone", "phone_number", "mobile"])
        email = _first_value(normalized, ["email", "mail"])
        content_parts = [part for part in [title, number, email] if part]
        return Artifact(
            artifact_type=ArtifactType.CONTACT,
            source_path=str(path),
            source_format=source_format,
            title=title or "Contact",
            content=" | ".join(content_parts) if content_parts else None,
            attributes=dict(record),
        )

    if keys & SMS_KEYS:
        title = _title_from_record(normalized, ["sender", "from", "address", "name", "title"])
        body = _first_value(normalized, ["body", "text", "message", "content", "sms"])
        timestamp = _first_value(normalized, ["date", "timestamp", "time", "sent", "received"])
        return Artifact(
            artifact_type=ArtifactType.SMS,
            source_path=str(path),
            source_format=source_format,
            title=title or (body[:80] if body else "SMS"),
            timestamp=_stringify(timestamp),
            content=_stringify(body),
            attributes=dict(record),
        )

    if keys & CALL_KEYS:
        number = _first_value(normalized, ["number", "phone", "address", "caller", "callee"])
        direction = _first_value(normalized, ["direction", "type", "status"])
        duration = _first_value(normalized, ["duration", "length", "seconds"])
        title = "Call"
        if number:
            title = f"Call {number}"
        if direction:
            title = f"{direction} {title}".strip()
        return Artifact(
            artifact_type=ArtifactType.CALL,
            source_path=str(path),
            source_format=source_format,
            title=title,
            content=_stringify(duration),
            attributes=dict(record),
        )

    if keys & CALENDAR_KEYS:
        title = _title_from_record(normalized, ["title", "subject", "event", "name"])
        start = _first_value(normalized, ["start", "begin", "date"])
        end = _first_value(normalized, ["end", "finish"])
        return Artifact(
            artifact_type=ArtifactType.CALENDAR,
            source_path=str(path),
            source_format=source_format,
            title=title or "Calendar Event",
            timestamp=_stringify(start),
            content=_join_non_empty([_stringify(start), _stringify(end)]),
            attributes=dict(record),
        )

    if _looks_like_file_artifact(normalized):
        title = _title_from_record(normalized, ["path", "filename", "file", "name", "title"])
        return Artifact(
            artifact_type=ArtifactType.FILE,
            source_path=str(path),
            source_format=source_format,
            title=title or "File",
            content=_first_value(normalized, ["path", "filename", "uri", "location"]),
            attributes=dict(record),
        )

    return None


def _looks_like_file_artifact(record: dict[str, Any]) -> bool:
    keys = set(record)
    return bool(keys & {"path", "filename", "file", "uri", "location"})


def _title_from_record(record: dict[str, Any], candidates: Iterable[str]) -> str | None:
    for key in candidates:
        value = record.get(key)
        if value not in (None, ""):
            return _stringify(value)
    return None


def _first_value(record: dict[str, Any], candidates: Iterable[str]) -> str | None:
    for key in candidates:
        value = record.get(key)
        if value not in (None, ""):
            return _stringify(value)
    return None


def _stringify(value: Any) -> str:
    if isinstance(value, str):
        return value.strip()
    if value is None:
        return ""
    return json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else str(value)


def _join_non_empty(parts: Iterable[str]) -> str | None:
    values = [part for part in parts if part]
    return " | ".join(values) if values else None


def _fallback_artifacts(inventory: list[FileInventoryEntry]) -> list[Artifact]:
    return [
        Artifact(
            artifact_type=ArtifactType.FILE,
            source_path=entry.path,
            source_format=entry.detected_format,
            title=Path(entry.path).name,
            content=f"{entry.size_bytes} bytes",
            attributes={"sha256": entry.sha256},
        )
        for entry in inventory
    ]
