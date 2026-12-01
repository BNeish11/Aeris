from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any, Iterable

from backend.app.ingestion.adapters import SourceRecord


@dataclass(frozen=True)
class MaterialEvent:
    event_id: str
    event_version: str
    cause: str
    severity: str
    affected_ids: tuple[str, ...]
    evidence: dict[str, Any]


def detect_material_events(
    current: Iterable[SourceRecord],
    previous: dict[str, SourceRecord] | None = None,
) -> tuple[MaterialEvent, ...]:
    prior = previous or {}
    events: list[MaterialEvent] = []
    for record in current:
        old = prior.get(record.source_record_id)
        if old is not None and old.content_hash == record.content_hash:
            continue
        cause, severity = _classify(record.payload)
        if cause is None:
            continue
        event_version = record.source_version
        event_id = _stable_id(record.source_name, record.source_record_id, event_version, cause)
        events.append(
            MaterialEvent(
                event_id,
                event_version,
                cause,
                severity,
                (record.source_record_id,),
                {
                    "source_name": record.source_name,
                    "source_record_id": record.source_record_id,
                    "content_hash": record.content_hash,
                },
            )
        )
    return tuple(events)


def _classify(payload: dict[str, Any]) -> tuple[str | None, str]:
    status = str(payload.get("status", "")).lower()
    category = str(payload.get("flight_category", "")).upper()
    if status in {"cancelled", "canceled"}:
        return "flight-cancellation", "high"
    if status in {"delayed", "late"}:
        return "flight-delay", "medium"
    if payload.get("crew_shortage"):
        return "crew-shortage", "high"
    if payload.get("aircraft_unavailable"):
        return "aircraft-unavailable", "high"
    if payload.get("missed_connection"):
        return "missed-connection", "high"
    if payload.get("resource_shortage"):
        return "resource-shortage", "medium"
    if category in {"IFR", "LIFR"} or payload.get("weather_restriction"):
        return "weather-restriction", "high" if category == "LIFR" else "medium"
    return None, "monitoring"


def _stable_id(source: str, record_id: str, version: str, cause: str) -> str:
    raw = json.dumps([source, record_id, version, cause], separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()[:32]
