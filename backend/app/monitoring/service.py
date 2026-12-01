from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.db.engines import create_engine_for
from backend.app.ingestion.adapters import SourceRecord
from backend.app.ingestion.reconciliation import reconcile_records
from backend.app.models import (
    Base,
    IngestionRecord,
    OperationalEvent,
    SourceHealth,
)

from .events import MaterialEvent


def persist_records(
    environment: str,
    records: list[SourceRecord],
    *,
    root=None,
    now: datetime | None = None,
    freshness_seconds: int = 1_800,
) -> tuple[int, tuple[str, ...]]:
    """Reconcile and persist a poll while retaining each accepted raw payload."""
    current_time = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    engine = create_engine_for(environment, root)
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        previous_rows = session.scalars(
            select(IngestionRecord).where(IngestionRecord.environment == environment)
        ).all()
        previous = {
            (row.source_record_id, row.source_version): SourceRecord(
                row.source_name,
                row.source_record_id,
                row.source_version,
                row.observed_at,
                row.raw_payload,
                "unknown",
            )
            for row in previous_rows
        }
        result = reconcile_records(
            records,
            previous,
            now=current_time,
            freshness_seconds=freshness_seconds,
        )
        inserted = 0
        for record in result.accepted:
            identity = (
                f"{environment}:{record.source_name}:{record.source_record_id}:"
                f"{record.source_version}"
            )
            if session.get(IngestionRecord, identity):
                continue
            session.add(
                IngestionRecord(
                    id=identity[:64],
                    environment=environment,
                    source_name=record.source_name,
                    source_record_id=record.source_record_id,
                    source_version=record.source_version,
                    observed_at=record.observed_at,
                    received_at=current_time,
                    valid_until=record.observed_at
                    + timedelta(seconds=freshness_seconds),
                    freshness_status=result.freshness[record.source_record_id],
                    status="accepted",
                    content_hash=record.content_hash,
                    raw_payload=record.payload,
                    quality={"provenance_class": record.provenance_class},
                )
            )
            inserted += 1
        for source_name in {record.source_name for record in records}:
            source_records = [r for r in records if r.source_name == source_name]
            latest = max(source_records, key=lambda r: r.observed_at, default=None)
            health_id = f"{environment}:{source_name}"
            health = session.get(SourceHealth, health_id)
            if health is None:
                health = SourceHealth(
                    id=health_id,
                    environment=environment,
                    source_name=source_name,
                    status="healthy",
                    updated_at=current_time,
                )
                session.add(health)
            health.status = (
                "stale"
                if latest is not None
                and current_time - latest.observed_at
                > timedelta(seconds=freshness_seconds)
                else "healthy"
            )
            health.last_observed_at = latest.observed_at if latest else None
            health.last_received_at = current_time
            health.freshness_deadline = (
                latest.observed_at + timedelta(seconds=freshness_seconds)
                if latest
                else None
            )
            health.last_error = None
        session.commit()
        result_ids = tuple(record.source_record_id for record in result.accepted)
    engine.dispose()
    return inserted, result_ids


def persist_events(
    environment: str,
    snapshot_id: str,
    events: tuple[MaterialEvent, ...],
    *,
    root=None,
    detected_at: datetime | None = None,
) -> int:
    event_time = (detected_at or datetime.now(timezone.utc)).astimezone(timezone.utc)
    engine = create_engine_for(environment, root)
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        inserted = 0
        for event in events:
            if session.get(OperationalEvent, event.event_id):
                continue
            session.add(
                OperationalEvent(
                    id=event.event_id,
                    environment=environment,
                    snapshot_id=snapshot_id,
                    status="monitoring",
                    event_version=event.event_version,
                    cause=event.cause,
                    severity=event.severity,
                    detected_at=event_time,
                    affected_ids=list(event.affected_ids),
                    evidence=event.evidence,
                )
            )
            inserted += 1
        session.commit()
    engine.dispose()
    return inserted
