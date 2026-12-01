from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Iterable

from .adapters import SourceRecord


@dataclass(frozen=True)
class ReconciliationIssue:
    source_record_id: str
    status: str
    reason: str


@dataclass(frozen=True)
class ReconciliationResult:
    accepted: tuple[SourceRecord, ...]
    issues: tuple[ReconciliationIssue, ...]
    freshness: dict[str, str]


def reconcile_records(
    records: Iterable[SourceRecord],
    previous: dict[tuple[str, str], SourceRecord] | None = None,
    *,
    now: datetime | None = None,
    freshness_seconds: int = 1_800,
) -> ReconciliationResult:
    if freshness_seconds < 0:
        raise ValueError("freshness_seconds must not be negative")
    current_time = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    prior = previous or {}
    accepted: list[SourceRecord] = []
    issues: list[ReconciliationIssue] = []
    freshness: dict[str, str] = {}
    seen: dict[tuple[str, str], str] = {}
    for record in records:
        key = (record.source_record_id, record.source_version)
        if not record.source_record_id or not record.source_version:
            issues.append(
                ReconciliationIssue(
                    record.source_record_id,
                    "rejected",
                    "missing-source-identity",
                )
            )
            continue
        if key in seen:
            issue_status = "duplicate" if seen[key] == record.content_hash else "conflict"
            issues.append(
                ReconciliationIssue(
                    record.source_record_id,
                    issue_status,
                    "duplicate-poll-record"
                    if issue_status == "duplicate"
                    else "version-content-conflict",
                )
            )
            continue
        seen[key] = record.content_hash
        old = prior.get(key)
        if old is not None and old.content_hash != record.content_hash:
            issues.append(
                ReconciliationIssue(record.source_record_id, "conflict", "version-content-conflict")
            )
            continue
        if old is not None and _as_utc(record.observed_at) < _as_utc(old.observed_at):
            issues.append(
                ReconciliationIssue(record.source_record_id, "late", "out-of-order-observation")
            )
            continue
        age = current_time - _as_utc(record.observed_at)
        freshness_status = "fresh" if age <= timedelta(seconds=freshness_seconds) else "stale"
        freshness[record.source_record_id] = freshness_status
        accepted.append(record)
    return ReconciliationResult(tuple(accepted), tuple(issues), freshness)


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def material_changes(
    previous: dict[str, SourceRecord],
    current: Iterable[SourceRecord],
) -> tuple[SourceRecord, ...]:
    """Return records whose source version or payload materially changed."""
    changes: list[SourceRecord] = []
    for record in current:
        old = previous.get(record.source_record_id)
        if old is None or old.source_version != record.source_version:
            changes.append(record)
        elif old.content_hash != record.content_hash:
            changes.append(record)
    return tuple(changes)
