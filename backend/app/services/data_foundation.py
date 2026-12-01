from datetime import datetime, time, timezone
from pathlib import Path
from uuid import uuid4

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


def seed_environment(
    environment: str,
    root: Path | None = None,
    seed: int = 20261130,
    days: int = 30,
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
        event_id = f"{context.environment}-scenario-{seed}"
        analysis_id = f"{context.environment}-analysis-{seed}"
        candidate_id = f"{context.environment}-candidate-{seed}"
        affected_flights = [flight["id"] for flight in network.flights[:3]]
        session.merge(
            OperationalEvent(
                id=event_id,
                environment=context.environment,
                snapshot_id=snapshot_id,
                status="active",
                event_version="synthetic-scenario-1",
                cause="synthetic-weather-delay",
                severity="high",
                detected_at=datetime.now(timezone.utc),
                affected_ids=affected_flights,
                evidence={
                    "provenance": "synthetic_generated",
                    "scenario_name": "Morning network disruption",
                    "description": "Synthetic delay used to exercise the decision-support workflow.",
                },
            )
        )
        session.merge(
            AnalysisRun(
                id=analysis_id,
                environment=context.environment,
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
                    "scenario_name": "Morning network disruption",
                    "description": "Synthetic delay used to exercise the decision-support workflow.",
                    "candidate_version": 1,
                    "event_id": event_id,
                    "evidence_ids": [event_id],
                    "rule_version": "phase5-1",
                    "compliance_facts": {
                        "aircraft_ready": True,
                        "crew_eligible": True,
                        "airport_permitted": True,
                        "passengers_accommodated": True,
                        "resources_fulfilled": True,
                        "approval_within_limit": True,
                    },
                    "simulated_effects": [{"type": "schedule_recovery", "affected_flights": affected_flights}],
                    "provenance": "synthetic_generated",
                },
            )
        )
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
    return seed_environment("test", root=root, seed=seed, days=days)
