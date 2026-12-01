from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from hashlib import sha256
from typing import Iterable, Mapping, Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import (
    Aircraft,
    CandidatePlan,
    CrewMember,
    Flight,
    FlightCrewAssignment,
    ItinerarySegment,
    PassengerGroup,
    RecoveryResource,
)


Status = str


@dataclass(frozen=True)
class CheckResult:
    status: Status
    reasons: tuple[str, ...] = ()
    evidence_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class DependencyGraph:
    edges: Mapping[str, tuple[str, ...]]

    def downstream(self, flight_id: str) -> tuple[str, ...]:
        visited: set[str] = set()
        queue = deque(self.edges.get(flight_id, ()))
        while queue:
            current = queue.popleft()
            if current in visited or current == flight_id:
                continue
            visited.add(current)
            queue.extend(self.edges.get(current, ()))
        return tuple(sorted(visited))


@dataclass(frozen=True)
class PassengerImpact:
    affected_passengers: int
    connecting_passengers: int
    missed_connection_groups: int
    later_capacity: int
    special_service_groups: int
    evidence_ids: tuple[str, ...]


@dataclass(frozen=True)
class ResourceAllocation:
    status: Status
    allocations: Mapping[str, int]
    cost: Decimal
    reasons: tuple[str, ...] = ()


@dataclass(frozen=True)
class Candidate:
    id: str
    kind: str
    snapshot_id: str
    event_id: str
    status: Status
    action_list: tuple[str, ...]
    dependencies: tuple[str, ...]
    affected_flights: tuple[str, ...]
    resource_reservations: Mapping[str, int]
    expected_outcomes: Mapping[str, int]
    assumptions: tuple[str, ...]
    reasons: tuple[str, ...]


def build_dependency_graph(
    flights: Iterable[Flight],
    segments: Iterable[ItinerarySegment],
) -> DependencyGraph:
    edges: dict[str, set[str]] = defaultdict(set)
    by_aircraft: dict[str, list[Flight]] = defaultdict(list)
    for flight in flights:
        if flight.aircraft_id:
            by_aircraft[flight.aircraft_id].append(flight)
    for aircraft_flights in by_aircraft.values():
        ordered = sorted(aircraft_flights, key=lambda flight: flight.departure_at)
        for previous, following in zip(ordered, ordered[1:]):
            edges[previous.id].add(following.id)
    by_itinerary: dict[str, list[ItinerarySegment]] = defaultdict(list)
    for segment in segments:
        by_itinerary[segment.itinerary_id].append(segment)
    for itinerary_segments in by_itinerary.values():
        ordered = sorted(itinerary_segments, key=lambda segment: segment.segment_order)
        for previous, following in zip(ordered, ordered[1:]):
            edges[previous.flight_id].add(following.flight_id)
    return DependencyGraph(
        {flight_id: tuple(sorted(next_ids)) for flight_id, next_ids in edges.items()}
    )


def check_aircraft(
    flight: Flight,
    aircraft: Aircraft | None,
    *,
    next_flight: Flight | None = None,
    current_location: str | None = None,
    required_type: str | None = None,
    maintenance_restricted: bool | None = False,
) -> CheckResult:
    reasons: list[str] = []
    if aircraft is None:
        return CheckResult("Review", ("aircraft-record-missing",), (flight.id,))
    if required_type and aircraft.aircraft_type != required_type:
        reasons.append("aircraft-type-mismatch")
    if current_location and current_location != flight.origin:
        reasons.append("aircraft-location-mismatch")
    if maintenance_restricted is None:
        reasons.append("maintenance-status-unknown")
    elif maintenance_restricted:
        reasons.append("aircraft-maintenance-restricted")
    if next_flight:
        turnaround = next_flight.departure_at - flight.arrival_at
        if turnaround < timedelta(minutes=45):
            reasons.append("turnaround-too-short")
        if next_flight.origin != flight.destination:
            reasons.append("next-leg-location-conflict")
    if any(reason.endswith("unknown") for reason in reasons):
        return CheckResult("Review", tuple(reasons), (flight.id, aircraft.id))
    return CheckResult(
        "Block" if reasons else "Pass",
        tuple(reasons),
        (flight.id, aircraft.id),
    )


def check_crew(
    flight: Flight,
    assignments: Sequence[FlightCrewAssignment],
    crew: Mapping[str, CrewMember],
    *,
    overlapping_crew_ids: set[str] | None = None,
) -> CheckResult:
    reasons: list[str] = []
    if len({assignment.crew_member_id for assignment in assignments}) != len(assignments):
        reasons.append("duplicate-crew-assignment")
    pilots = [item for item in assignments if item.assignment_role == "pilot"]
    attendants = [
        item for item in assignments if item.assignment_role == "flight_attendant"
    ]
    if len(pilots) < 2:
        reasons.append("insufficient-pilots")
    if len(attendants) < 3:
        reasons.append("insufficient-flight-attendants")
    for assignment in assignments:
        member = crew.get(assignment.crew_member_id)
        if member is None:
            reasons.append("crew-record-missing")
        elif member.role != assignment.assignment_role:
            reasons.append("crew-role-mismatch")
        elif member.duty_hours_remaining is None:
            reasons.append("duty-input-unknown")
    if overlapping_crew_ids:
        reasons.append("overlapping-crew-duty")
    if any("missing" in reason or "unknown" in reason for reason in reasons):
        status = "Review"
    else:
        status = "Block" if reasons else "Pass"
    return CheckResult(status, tuple(sorted(set(reasons))), (flight.id,))


def calculate_passenger_impact(
    session: Session,
    affected_flight_ids: Sequence[str],
) -> PassengerImpact:
    if not affected_flight_ids:
        return PassengerImpact(0, 0, 0, 0, 0, ())
    groups = session.scalars(
        select(PassengerGroup).where(PassengerGroup.flight_id.in_(affected_flight_ids))
    ).all()
    affected_flights = session.scalars(
        select(Flight).where(Flight.id.in_(affected_flight_ids))
    ).all()
    reference_time = max(
        (flight.arrival_at for flight in affected_flights),
        default=datetime.min,
    )
    later_flights = session.scalars(
        select(Flight).where(Flight.departure_at > reference_time)
    ).all()
    later_capacity = sum(flight.capacity for flight in later_flights)
    connecting = sum(group.connecting_count for group in groups)
    return PassengerImpact(
        sum(group.passenger_count for group in groups),
        connecting,
        sum(1 for group in groups if group.connecting_count > 0),
        later_capacity,
        0,
        tuple(group.id for group in groups),
    )


def allocate_resources(
    resources: Sequence[RecoveryResource],
    demand: Mapping[str, int],
    *,
    rates: Mapping[str, Decimal] | None = None,
) -> ResourceAllocation:
    available = {resource.resource_type: resource.available for resource in resources}
    allocations: dict[str, int] = {}
    reasons: list[str] = []
    for resource_type, requested in demand.items():
        if requested < 0:
            reasons.append(f"negative-demand:{resource_type}")
            continue
        if resource_type not in available:
            reasons.append(f"resource-type-missing:{resource_type}")
            continue
        if requested > available[resource_type]:
            reasons.append(f"resource-capacity-exceeded:{resource_type}")
            continue
        allocations[resource_type] = requested
    if reasons:
        return ResourceAllocation("Block", allocations, Decimal("0"), tuple(reasons))
    if rates is None or any(resource_type not in rates for resource_type in allocations):
        return ResourceAllocation(
            "Review",
            allocations,
            Decimal("0"),
            ("resource-rate-unknown",),
        )
    cost = sum(
        (Decimal(quantity) * rates[resource_type] for resource_type, quantity in allocations.items()),
        Decimal("0"),
    )
    return ResourceAllocation("Pass", allocations, cost)


def generate_candidates(
    event_id: str,
    snapshot_id: str,
    affected_flights: Sequence[str],
    *,
    graph: DependencyGraph,
    resource_allocation: ResourceAllocation,
    passenger_impact: PassengerImpact,
) -> tuple[Candidate, ...]:
    downstream = graph.downstream(affected_flights[0]) if affected_flights else ()
    affected = tuple(sorted(set(affected_flights) | set(downstream)))
    base_reasons: list[str] = list(resource_allocation.reasons)
    if passenger_impact.affected_passengers and passenger_impact.later_capacity == 0:
        base_reasons.append("later-capacity-unknown-or-unavailable")
    status = "eligible" if not base_reasons and resource_allocation.status == "Pass" else "review"
    candidates: list[Candidate] = []
    for kind, action in (
        ("rotation-restoration", "restore-aircraft-rotation"),
        ("passenger-protection", "protect-passenger-connections"),
        ("lower-cost-recovery", "use-lowest-cost-available-resources"),
    ):
        raw_id = f"{event_id}:{snapshot_id}:{kind}:{','.join(affected)}"
        candidate_id = sha256(raw_id.encode()).hexdigest()[:32]
        candidates.append(
            Candidate(
                candidate_id,
                kind,
                snapshot_id,
                event_id,
                status,
                (action,),
                affected,
                affected,
                resource_allocation.allocations,
                {
                    "affected_passengers": passenger_impact.affected_passengers,
                    "later_capacity": passenger_impact.later_capacity,
                },
                ("candidate is non-executable in Phase 3",),
                tuple(base_reasons),
            )
        )
    return tuple(candidates)


def persist_candidates(
    session: Session,
    candidates: Iterable[Candidate],
    *,
    analysis_run_id: str,
) -> int:
    inserted = 0
    for candidate in candidates:
        if session.get(CandidatePlan, candidate.id):
            continue
        session.add(
            CandidatePlan(
                id=candidate.id,
                analysis_run_id=analysis_run_id,
                status=candidate.status,
                details={
                    "kind": candidate.kind,
                    "snapshot_id": candidate.snapshot_id,
                    "action_list": candidate.action_list,
                    "dependencies": candidate.dependencies,
                    "affected_flights": candidate.affected_flights,
                    "resource_reservations": dict(candidate.resource_reservations),
                    "expected_outcomes": dict(candidate.expected_outcomes),
                    "assumptions": candidate.assumptions,
                    "reasons": candidate.reasons,
                    "executable": False,
                },
            )
        )
        inserted += 1
    return inserted
