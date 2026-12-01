import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.db.engines import create_engine_for
from backend.app.models import (
    AnalysisRun,
    Aircraft,
    CrewMember,
    Flight,
    FlightCrewAssignment,
    ItinerarySegment,
    RecoveryResource,
    StateSnapshot,
)
from backend.app.services.data_foundation import seed_environment
from backend.app.services.deterministic import (
    allocate_resources,
    build_dependency_graph,
    calculate_passenger_impact,
    check_aircraft,
    check_crew,
    generate_candidates,
    persist_candidates,
)


class Phase3DeterministicTest(unittest.TestCase):
    def test_dependency_graph_traverses_without_cycles(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            seed_environment("test", root=root, seed=10, days=1)
            engine = create_engine_for("test", root)
            with Session(engine) as session:
                flights = session.scalars(select(Flight).order_by(Flight.id)).all()
                segments = session.scalars(select(ItinerarySegment)).all()
                graph = build_dependency_graph(flights, segments)
                downstream = graph.downstream(flights[0].id)
                self.assertNotIn(flights[0].id, downstream)
                self.assertEqual(len(downstream), len(set(downstream)))
            engine.dispose()

    def test_aircraft_and_crew_checks_are_evidence_based(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            seed_environment("test", root=root, seed=11, days=1)
            engine = create_engine_for("test", root)
            with Session(engine) as session:
                flight = session.scalar(select(Flight))
                aircraft = session.get(Aircraft, flight.aircraft_id)
                assignments = session.scalars(
                    select(FlightCrewAssignment).where(
                        FlightCrewAssignment.flight_id == flight.id
                    )
                ).all()
                crew = {
                    member.id: member
                    for member in session.scalars(select(CrewMember)).all()
                }
                self.assertEqual(check_aircraft(flight, aircraft).status, "Pass")
                self.assertEqual(check_crew(flight, assignments, crew).status, "Pass")
                self.assertEqual(check_aircraft(flight, None).status, "Review")
            engine.dispose()

    def test_resource_allocation_blocks_overcommit_and_requires_rates(self) -> None:
        resource = RecoveryResource(
            id="H1",
            resource_type="hotel",
            name="Hotel",
            location="MCI",
            capacity=10,
            available=3,
            provenance_class="synthetic_generated",
        )
        self.assertEqual(allocate_resources([resource], {"hotel": 4}).status, "Block")
        self.assertEqual(allocate_resources([resource], {"hotel": 2}).status, "Review")
        allocation = allocate_resources(
            [resource],
            {"hotel": 2},
            rates={"hotel": Decimal("100.00")},
        )
        self.assertEqual(allocation.status, "Pass")
        self.assertEqual(allocation.cost, Decimal("200.00"))

    def test_candidates_are_distinct_deterministic_and_non_executable(self) -> None:
        allocation = allocate_resources(
            [
                RecoveryResource(
                    id="H1",
                    resource_type="hotel",
                    name="Hotel",
                    location="MCI",
                    capacity=10,
                    available=10,
                    provenance_class="synthetic_generated",
                )
            ],
            {"hotel": 2},
            rates={"hotel": Decimal("100")},
        )
        from backend.app.services.deterministic import DependencyGraph, PassengerImpact

        impact = PassengerImpact(10, 2, 1, 100, 0, ("PG1",))
        graph = DependencyGraph({"F1": ("F2",), "F2": ()})
        candidates = generate_candidates(
            "event-1",
            "snapshot-1",
            ("F1",),
            graph=graph,
            resource_allocation=allocation,
            passenger_impact=impact,
        )
        self.assertEqual(len({candidate.id for candidate in candidates}), 3)
        self.assertTrue(all(not candidate.status == "executing" for candidate in candidates))
        self.assertEqual(candidates, generate_candidates(
            "event-1",
            "snapshot-1",
            ("F1",),
            graph=graph,
            resource_allocation=allocation,
            passenger_impact=impact,
        ))

    def test_candidate_persistence_requires_analysis_run_and_is_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            seed_environment("test", root=root, seed=12, days=1)
            engine = create_engine_for("test", root)
            with Session(engine) as session:
                snapshot_id = session.scalar(select(StateSnapshot)).id
                analysis = AnalysisRun(
                    id="analysis-1",
                    environment="test",
                    snapshot_id=snapshot_id,
                    status="completed",
                )
                session.add(analysis)
                session.flush()
                resource = RecoveryResource(
                    id="H2",
                    resource_type="hotel",
                    name="Hotel",
                    location="MCI",
                    capacity=10,
                    available=10,
                    provenance_class="synthetic_generated",
                )
                allocation = allocate_resources([resource], {"hotel": 1}, rates={"hotel": Decimal("1")})
                from backend.app.services.deterministic import DependencyGraph, PassengerImpact

                candidates = generate_candidates(
                    "event-2",
                    "snapshot-1",
                    ("F1",),
                    graph=DependencyGraph({}),
                    resource_allocation=allocation,
                    passenger_impact=PassengerImpact(0, 0, 0, 0, 0, ()),
                )
                self.assertEqual(persist_candidates(session, candidates, analysis_run_id=analysis.id), 3)
                session.commit()
                self.assertEqual(persist_candidates(session, candidates, analysis_run_id=analysis.id), 0)
            engine.dispose()


if __name__ == "__main__":
    unittest.main()
