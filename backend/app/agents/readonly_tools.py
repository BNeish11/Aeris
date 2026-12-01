from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import (
    Aircraft,
    CandidatePlan,
    CrewMember,
    Flight,
    OperationalEvent,
    PassengerGroup,
    RecoveryResource,
    StateSnapshot,
)

from .contracts import EventContext


@dataclass(frozen=True)
class ReadOnlyToolContext:
    event: EventContext


class ReadOnlyTools:
    """Snapshot-bound queries; this class has no write or arbitrary SQL methods."""

    def __init__(self, session: Session, context: EventContext) -> None:
        self.session = session
        self.context = ReadOnlyToolContext(context)
        snapshot = session.get(StateSnapshot, context.snapshot_id)
        if snapshot is None or snapshot.environment != context.mode:
            raise ValueError("snapshot is missing or belongs to another environment")
        event = session.get(OperationalEvent, context.event_id)
        if event is None or event.environment != context.mode:
            raise ValueError("event is missing or belongs to another environment")
        if event.event_version != context.event_version or event.snapshot_id != context.snapshot_id:
            raise ValueError("event does not match the immutable context")

    def flights(self, ids: tuple[str, ...] = ()) -> list[Flight]:
        statement = select(Flight)
        if ids:
            statement = statement.where(Flight.id.in_(ids))
        return list(self.session.scalars(statement).all())

    def aircraft(self, ids: tuple[str, ...] = ()) -> list[Aircraft]:
        statement = select(Aircraft)
        if ids:
            statement = statement.where(Aircraft.id.in_(ids))
        return list(self.session.scalars(statement).all())

    def crew(self, ids: tuple[str, ...] = ()) -> list[CrewMember]:
        statement = select(CrewMember)
        if ids:
            statement = statement.where(CrewMember.id.in_(ids))
        return list(self.session.scalars(statement).all())

    def passengers(self, flight_ids: tuple[str, ...] = ()) -> list[PassengerGroup]:
        statement = select(PassengerGroup)
        if flight_ids:
            statement = statement.where(PassengerGroup.flight_id.in_(flight_ids))
        return list(self.session.scalars(statement).all())

    def resources(self) -> list[RecoveryResource]:
        return list(self.session.scalars(select(RecoveryResource)).all())

    def event(self) -> OperationalEvent:
        return self.session.get(OperationalEvent, self.context.event.event_id)

    def candidates(self, ids: tuple[str, ...] = ()) -> list[CandidatePlan]:
        statement = select(CandidatePlan)
        if ids:
            statement = statement.where(CandidatePlan.id.in_(ids))
        candidates = list(self.session.scalars(statement).all())
        for candidate in candidates:
            if candidate.details.get("snapshot_id") != self.context.event.snapshot_id:
                raise ValueError("candidate is outside the immutable snapshot")
        return candidates

    def deterministic_facts(self) -> dict[str, Any]:
        return {
            "flight_count": len(self.flights()),
            "resource_count": len(self.resources()),
            "mode": self.context.event.mode,
            "snapshot_id": self.context.event.snapshot_id,
        }
