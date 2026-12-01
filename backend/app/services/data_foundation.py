from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4
import random

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..db.context import EnvironmentContext
from ..db.engines import create_engine_for
from ..ingestion.workbook_reader import inspect_workbook, normalize_airport_code
from ..ingestion.airport_reference import (
    AIRPORTS_BY_CODE,
    FAA_LOCATION_IDENTIFIER_SOURCE,
)
from ..models import (
    Airport,
    Aircraft,
    AuditEvent,
    Base,
    CrewMember,
    Flight,
    FlightCrewAssignment,
    ImportBatch,
    Itinerary,
    ItinerarySegment,
    AnalysisRun,
    CandidatePlan,
    PassengerGroup,
    OperationalEvent,
    RecoveryResource,
    SourceRegistry,
    StagedWorkbookRow,
    StateSnapshot,
)
from ..services.compliance_scoring import calculate_health, persist_health
from ..simulation.generator import TARGETS, generate_network


def stage_workbook(path: Path, environment: str = "test", root: Path | None = None) -> int:
    if environment not in {"live", "test"}:
        raise ValueError("environment must be 'live' or 'test'")
    report = inspect_workbook(path)
    engine = create_engine_for(environment, root)
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        source = SourceRegistry(
            name=path.name,
            source_kind="workbook",
            provenance_class="synthetic_imported",
            file_hash=report.file_hash,
            scenario_date="2026-10-06",
            metadata_json={"read_only": True, "path": str(path)},
        )
        session.add(source)
        session.flush()
        batch = ImportBatch(
            source_id=source.id,
            started_at=datetime.now(timezone.utc),
            status="completed",
        )
        session.add(batch)
        session.flush()
        for row in report.rows:
            session.add(
                StagedWorkbookRow(
                    batch_id=batch.id,
                    sheet_name=row["sheet_name"],
                    row_number=row["row_number"],
                    raw_values=row["raw_values"],
                    row_status="staged",
                )
            )
        session.commit()
        batch_id = batch.id
    engine.dispose()
    return batch_id


def import_mci_workbook(
    path: Path,
    environment: str = "test",
    root: Path | None = None,
) -> int:
    """Stage the workbook and promote validated aircraft/flights/passenger rows."""
    batch_id = stage_workbook(path, environment, root)
    engine = create_engine_for(environment, root)
    with Session(engine) as session:
        batch = session.get(ImportBatch, batch_id)
        if batch is None:
            raise LookupError(f"Import batch {batch_id} was not found")
        source = session.get(SourceRegistry, batch.source_id)
        if source is None:
            raise LookupError(f"Source for batch {batch_id} was not found")
        static_source = session.scalar(
            select(SourceRegistry).where(SourceRegistry.name == "FAA static airport reference")
        )
        if static_source is None:
            static_source = SourceRegistry(
                name="FAA static airport reference",
                source_kind="public-static",
                provenance_class="verified_public",
                metadata_json={"url": FAA_LOCATION_IDENTIFIER_SOURCE},
            )
            session.add(static_source)
            session.flush()
        for reference in AIRPORTS_BY_CODE.values():
            session.merge(
                Airport(
                    id=reference.code,
                    original_code=reference.code,
                    name=reference.name,
                    timezone=reference.timezone,
                    source_id=static_source.id,
                )
            )
        rows = session.scalars(
            select(StagedWorkbookRow).where(StagedWorkbookRow.batch_id == batch_id)
        ).all()
        for row in rows:
            values = row.raw_values
            if row.sheet_name == "Aircraft" and values.get("Aircraft ID"):
                session.merge(
                    Aircraft(
                        id=str(values["Aircraft ID"]),
                        aircraft_type=str(values.get("Type") or "unknown"),
                        source_id=source.id,
                        provenance_class="synthetic_imported",
                    )
                )
            if row.sheet_name != "Passenger Recovery" or not values.get("Flight ID"):
                continue
            destination, reason = normalize_airport_code(values.get("Destination"))
            if destination not in AIRPORTS_BY_CODE:
                reason = reason or "airport-not-in-verified-reference"
            if reason:
                row.row_status = "quarantined"
                row.reason = reason
                continue
            departure = datetime.combine(
                datetime.fromisoformat("2026-10-06").date(),
                time.fromisoformat(str(values.get("Departure") or "00:00")),
                tzinfo=timezone.utc,
            )
            flight_id = str(values["Flight ID"])
            session.merge(
                Flight(
                    id=flight_id,
                    origin="MCI",
                    destination=destination,
                    aircraft_id=str(values.get("Aircraft") or "") or None,
                    departure_at=departure,
                    arrival_at=departure,
                    status="imported",
                    provenance_class="synthetic_imported",
                )
            )
            session.merge(
                PassengerGroup(
                    id=f"IMPORTED-{flight_id}",
                    flight_id=flight_id,
                    passenger_count=int(values.get("Booked Pax") or 0),
                    connecting_count=int(values.get("Connecting Pax") or 0),
                    provenance_class="synthetic_imported",
                )
            )
            row.row_status = "canonical-imported"
        session.commit()
    engine.dispose()
    return batch_id


CRISIS_SCENARIOS: dict[str, dict[str, Any]] = {
    "weather_ground_stop": {
        "name": "Severe weather ground stop at MCI",
        "description": "Ground stop at MCI forces cancellations; the first three flights need recovery.",
        "cause": "severe-weather-ground-stop",
        "severity": "high",
        "facts": {},
    },
    "aircraft_out_of_service": {
        "name": "Aircraft removed from service",
        "description": "An aircraft on the affected flights fails a critical maintenance check.",
        "cause": "aircraft-maintenance-critical",
        "severity": "high",
        "facts": {"aircraft_ready": False},
    },
    "crew_legality_risk": {
        "name": "Crew duty-limit risk",
        "description": "Crew on the affected flights approach duty-hour limits with reserves short.",
        "cause": "crew-duty-limit",
        "severity": "high",
        "facts": {"crew_eligible": False},
    },
    "destination_airport_closure": {
        "name": "Destination airport closure",
        "description": "A destination airport is closed for part of the day.",
        "cause": "airport-closure",
        "severity": "critical",
        "facts": {"airport_permitted": False},
    },
    "hotel_seat_shortfall": {
        "name": "Hotel and seat shortfall",
        "description": "Passengers exceed available hotel rooms and later-flight seats.",
        "cause": "capacity-shortfall",
        "severity": "medium",
        "facts": {"passengers_accommodated": False},
    },
}
DEFAULT_TEST_SCENARIO = "weather_ground_stop"
LIVE_WORKBOOK = Path("docs") / "Southwest_MCI_Disruption_Recovery_Dataset.xlsx"


def _write_scenario(
    session: Session,
    environment: str,
    snapshot_id: str,
    network,
    seed: int,
    scenario_key: str,
) -> None:
    if scenario_key not in CRISIS_SCENARIOS:
        raise ValueError(f"unknown crisis scenario: {scenario_key}")
    definition = CRISIS_SCENARIOS[scenario_key]
    event_id = f"{environment}-scenario-{scenario_key}-{seed}"
    analysis_id = f"{environment}-analysis-{scenario_key}-{seed}"
    candidate_id = f"{environment}-candidate-{scenario_key}-{seed}"
    affected_flights = [flight["id"] for flight in network.flights[:3]]
    facts = {
        "aircraft_ready": True,
        "crew_eligible": True,
        "airport_permitted": True,
        "passengers_accommodated": True,
        "resources_fulfilled": True,
        "approval_within_limit": True,
        **definition["facts"],
    }
    session.merge(
        OperationalEvent(
            id=event_id,
            environment=environment,
            snapshot_id=snapshot_id,
            status="active",
            event_version=f"crisis-{scenario_key}-1",
            cause=definition["cause"],
            severity=definition["severity"],
            detected_at=datetime.now(timezone.utc),
            affected_ids=affected_flights,
            evidence={
                "provenance": "synthetic_generated",
                "scenario_key": scenario_key,
                "scenario_name": definition["name"],
                "description": definition["description"],
            },
        )
    )
    session.merge(
        AnalysisRun(
            id=analysis_id,
            environment=environment,
            snapshot_id=snapshot_id,
            status="available",
        )
    )
    session.merge(
        CandidatePlan(
            id=candidate_id,
            analysis_run_id=analysis_id,
            status="eligible",
            details={
                "scenario_key": scenario_key,
                "scenario_name": definition["name"],
                "description": definition["description"],
                "candidate_version": 1,
                "snapshot_id": snapshot_id,
                "event_id": event_id,
                "evidence_ids": [event_id],
                "rule_version": "phase5-1",
                "compliance_facts": facts,
                "simulated_effects": [
                    {"entity_type": "flight", "entity_id": flight_id, "status": "recovery_scheduled"}
                    for flight_id in affected_flights
                ],
                "provenance": "synthetic_generated",
            },
        )
    )


def _write_live_feed(session: Session, environment: str, snapshot_id: str, network: Any, seed: int) -> None:
    """Simulated live feed for Live: deterministic, every row labeled synthetic_generated.

    Writes health windows (scored through the same calculate_health path as execution),
    monitoring events, and audit ticks. Nothing here is operational data.
    """
    rng = random.Random(seed)
    now = datetime.now(timezone.utc)
    flight_ids = [flight["id"] for flight in network.flights]
    flight_total = len(flight_ids)
    crew_total = len(network.crew)
    aircraft_total = len(network.aircraft)
    passenger_total = network.itinerary_count
    resource_total = len(network.resources)
    previous_score = None
    for window in range(6):
        # Simulated pressure drifts over six windows; counts stay within denominators.
        flights_ok = flight_total - rng.randint(0, max(1, flight_total // 25))
        crew_ok = crew_total - rng.randint(0, max(1, crew_total // 30))
        aircraft_ok = aircraft_total - rng.randint(0, max(1, aircraft_total // 20))
        resources_ok = resource_total - rng.randint(0, max(1, resource_total // 5))
        areas = {
            "F": (flights_ok, flight_total, flight_total > 0),
            "A": (aircraft_ok, aircraft_total, aircraft_total > 0),
            "C": (crew_ok, crew_total, crew_total > 0),
            "P": (passenger_total, passenger_total, passenger_total > 0),
            "W": (1, 1, True),
            "R": (resources_ok, resource_total, resource_total > 0),
        }
        result = calculate_health(areas)
        row = persist_health(
            session,
            environment=environment,
            snapshot_id=snapshot_id,
            measurement_window=f"simulated-live-feed-{window:02d}",
            result=result,
            previous_score=previous_score,
        )
        previous_score = row.overall_score

    feed_causes = [
        ("weather_hold", "warning", "Weather hold at an origin airport; departures metered."),
        ("late_inbound_aircraft", "warning", "Inbound aircraft running late against the rotation plan."),
        ("crew_duty_pressure", "high", "Crew duty hours approaching the limit on a rotation."),
        ("maintenance_deferral", "high", "Aircraft maintenance deferral under review."),
        ("passenger_connection_risk", "warning", "Connecting passengers at risk of missing a connection."),
        ("resource_shortage", "monitoring", "Recovery resource availability below planned level."),
    ]
    for index in range(8):
        cause, severity, description = feed_causes[rng.randrange(len(feed_causes))]
        affected = rng.sample(flight_ids, k=min(3, len(flight_ids)))
        event_id = f"live-sim-{seed}-{index:02d}"
        if session.get(OperationalEvent, event_id) is None:
            session.add(
                OperationalEvent(
                    id=event_id,
                    environment=environment,
                    snapshot_id=snapshot_id,
                    status="monitoring",
                    event_version="simulated-feed-1",
                    cause=cause,
                    severity=severity,
                    detected_at=now - timedelta(minutes=(8 - index) * 45),
                    affected_ids=affected,
                    evidence={
                        "provenance": "synthetic_generated",
                        "feed": "simulated_live",
                        "description": description,
                    },
                )
            )

    for index in range(4):
        session.add(
            AuditEvent(
                id=uuid4().hex,
                environment=environment,
                action="simulated_feed_update",
                created_at=now - timedelta(minutes=(4 - index) * 20),
                details={
                    "provenance": "synthetic_generated",
                    "feed": "simulated_live",
                    "sequence": index,
                    "note": "Simulated live feed tick. Not operational data.",
                },
            )
        )


def build_live_database(
    root: Path | None = None,
    workbook: Path = LIVE_WORKBOOK,
    seed: int = 20261130,
    days: int = 30,
) -> str:
    """Build live.db: provided MCI workbook rows plus labeled synthetic baseline and simulated feed."""
    live_path = (root or Path.cwd()) / "live.db"
    if live_path.exists():
        live_path.unlink()
    import_mci_workbook(workbook, "live", root)
    return seed_environment("live", root=root, seed=seed, days=days, scenario=None)


def seed_environment(
    environment: str,
    root: Path | None = None,
    seed: int = 20261130,
    days: int = 30,
    scenario: str | None = None,
) -> str:
    context = EnvironmentContext(environment, f"phase1-{seed}")
    engine = create_engine_for(context.environment, root)
    Base.metadata.create_all(engine)
    network = generate_network(seed=seed, days=days)
    with Session(engine) as session:
        static_source = session.scalar(
            select(SourceRegistry).where(SourceRegistry.name == "FAA static airport reference")
        )
        if static_source is None:
            static_source = SourceRegistry(
                name="FAA static airport reference",
                source_kind="public-static",
                provenance_class="verified_public",
                metadata_json={"url": FAA_LOCATION_IDENTIFIER_SOURCE},
            )
            session.add(static_source)
            session.flush()
        for code in network.airports:
            reference = AIRPORTS_BY_CODE[code]
            session.merge(
                Airport(
                    id=code,
                    original_code=code,
                    name=reference.name,
                    timezone=reference.timezone,
                    source_id=static_source.id,
                )
            )
        for aircraft_id in network.aircraft:
            session.merge(
                Aircraft(
                    id=aircraft_id,
                    aircraft_type="737",
                    provenance_class="synthetic_generated",
                )
            )
        for member in network.crew:
            session.merge(
                CrewMember(
                    **member,
                    provenance_class="synthetic_generated",
                )
            )
        for flight in network.flights:
            session.merge(
                Flight(
                    **flight,
                    status="scheduled",
                    provenance_class="synthetic_generated",
                )
            )
        for resource in network.resources:
            session.merge(
                RecoveryResource(
                    **resource,
                    provenance_class="synthetic_generated",
                )
            )
        snapshot_id = f"{context.environment}-{uuid4().hex}"
        session.add(
            StateSnapshot(
                id=snapshot_id,
                environment=context.environment,
                scenario_id=context.scenario_id,
                seed=seed,
                generator_version=network.generator_version,
                validation_status="passed",
                created_at=datetime.now(timezone.utc),
                counts={
                    "airports": len(network.airports),
                    "aircraft": len(network.aircraft),
                    "flights": len(network.flights),
                    "crew": len(network.crew),
                    "resources": len(network.resources),
                    "passenger_groups": network.itinerary_count,
                },
            )
        )
        session.flush()
        if scenario is not None:
            _write_scenario(session, context.environment, snapshot_id, network, seed, scenario)
        if scenario is None and context.environment == "live":
            _write_live_feed(session, context.environment, snapshot_id, network, seed)
        crew_assignments = []
        for index, flight in enumerate(network.flights):
            pilot_start = (index * 2) % TARGETS["pilots"]
            attendant_start = (index * 3) % TARGETS["flight_attendants"]
            for offset in range(2):
                crew_assignments.append(
                    {
                        "id": f"{flight['id']}-P{offset}",
                        "flight_id": flight["id"],
                        "crew_member_id": f"P{(pilot_start + offset):03d}",
                        "assignment_role": "pilot",
                    }
                )
            for offset in range(3):
                crew_assignments.append(
                    {
                        "id": f"{flight['id']}-FA{offset}",
                        "flight_id": flight["id"],
                        "crew_member_id": f"FA{(attendant_start + offset):03d}",
                        "assignment_role": "flight_attendant",
                    }
                )
            if len(crew_assignments) >= 1_000:
                session.bulk_insert_mappings(FlightCrewAssignment, crew_assignments)
                crew_assignments.clear()
        if crew_assignments:
            session.bulk_insert_mappings(FlightCrewAssignment, crew_assignments)
        passenger_batch = []
        itinerary_batch = []
        segment_batch = []
        for group in network.passenger_groups():
            itinerary_batch.append(
                {
                    "id": group["itinerary_id"],
                    "snapshot_id": snapshot_id,
                    "provenance_class": "synthetic_generated",
                }
            )
            segment_batch.append(
                {
                    "id": f"{group['itinerary_id']}-S1",
                    "itinerary_id": group["itinerary_id"],
                    "flight_id": group["flight_id"],
                    "segment_order": 1,
                }
            )
            passenger_batch.append({**group, "provenance_class": "synthetic_generated"})
            if len(passenger_batch) == 10_000:
                session.bulk_insert_mappings(Itinerary, itinerary_batch)
                session.bulk_insert_mappings(ItinerarySegment, segment_batch)
                session.bulk_insert_mappings(PassengerGroup, passenger_batch)
                itinerary_batch.clear()
                segment_batch.clear()
                passenger_batch.clear()
        if itinerary_batch:
            session.bulk_insert_mappings(Itinerary, itinerary_batch)
            session.bulk_insert_mappings(ItinerarySegment, segment_batch)
        if passenger_batch:
            session.bulk_insert_mappings(PassengerGroup, passenger_batch)
        session.commit()
    engine.dispose()
    return snapshot_id


def reset_test_database(
    root: Path | None = None,
    seed: int = 20261130,
    days: int = 30,
    scenario: str | None = None,
) -> str:
    engine = create_engine_for("test", root)
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        for table in reversed(Base.metadata.sorted_tables):
            if table.name == AuditEvent.__tablename__:
                continue
            session.execute(delete(table))
        session.commit()
    engine.dispose()
    return seed_environment("test", root=root, seed=seed, days=days, scenario=scenario or DEFAULT_TEST_SCENARIO)
