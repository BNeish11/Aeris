import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.db.engines import create_engine_for
from backend.app.models import (
    AuditEvent,
    Flight,
    FlightCrewAssignment,
    Itinerary,
    ItinerarySegment,
    PassengerGroup,
    StateSnapshot,
)
from backend.app.services.data_foundation import reset_test_database, seed_environment


class Phase1IsolationTest(unittest.TestCase):
    def test_live_and_test_seeds_are_isolated(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            live_snapshot = seed_environment("live", root=root, seed=1, days=1)
            test_snapshot = seed_environment("test", root=root, seed=2, days=1)
            self.assertNotEqual(live_snapshot, test_snapshot)
            live_engine = create_engine_for("live", root)
            test_engine = create_engine_for("test", root)
            with Session(live_engine) as session:
                self.assertEqual(len(session.scalars(select(StateSnapshot)).all()), 1)
            with Session(test_engine) as session:
                self.assertEqual(len(session.scalars(select(StateSnapshot)).all()), 1)
            live_engine.dispose()
            test_engine.dispose()

    def test_test_reset_restores_baseline_and_preserves_audit(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            seed_environment("live", root=root, seed=1, days=1)
            baseline_id = seed_environment("test", root=root, seed=2, days=1)
            test_engine = create_engine_for("test", root)
            with Session(test_engine) as session:
                session.add(
                    AuditEvent(
                        id="audit-reset",
                        environment="test",
                        action="test-mutation",
                        created_at=datetime.now(timezone.utc),
                    )
                )
                session.execute(
                    Flight.__table__.update().values(status="mutated")
                )
                session.commit()
            test_engine.dispose()

            restored_id = reset_test_database(root=root, seed=2, days=1)
            self.assertNotEqual(baseline_id, restored_id)
            test_engine = create_engine_for("test", root)
            with Session(test_engine) as session:
                self.assertEqual(
                    session.scalar(
                        select(func.count()).select_from(Flight).where(
                            Flight.status == "mutated"
                        )
                    ),
                    0,
                )
                self.assertEqual(session.scalar(select(func.count()).select_from(StateSnapshot)), 1)
                self.assertEqual(session.scalar(select(func.count()).select_from(AuditEvent)), 1)
            test_engine.dispose()

    def test_generated_links_and_assignments_are_consistent(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            seed_environment("test", root=root, seed=3, days=1)
            engine = create_engine_for("test", root)
            with Session(engine) as session:
                flights = session.scalars(select(Flight)).all()
                self.assertTrue(flights)
                for flight in flights:
                    assignments = session.scalars(
                        select(FlightCrewAssignment).where(
                            FlightCrewAssignment.flight_id == flight.id
                        )
                    ).all()
                    self.assertEqual(len(assignments), 5)
                    self.assertEqual(
                        sorted(item.assignment_role for item in assignments),
                        ["flight_attendant"] * 3 + ["pilot"] * 2,
                    )
                    self.assertEqual(
                        len({item.crew_member_id for item in assignments}),
                        5,
                    )
                itinerary_count = session.scalar(select(func.count()).select_from(Itinerary))
                segment_count = session.scalar(select(func.count()).select_from(ItinerarySegment))
                passenger_count = session.scalar(select(func.count()).select_from(PassengerGroup))
                self.assertEqual(itinerary_count, passenger_count)
                self.assertEqual(segment_count, passenger_count)
                capacity_rows = session.execute(
                    select(
                        Flight.id,
                        Flight.capacity,
                        func.coalesce(func.sum(PassengerGroup.passenger_count), 0),
                    )
                    .join(PassengerGroup, PassengerGroup.flight_id == Flight.id)
                    .group_by(Flight.id, Flight.capacity)
                ).all()
                self.assertTrue(capacity_rows)
                self.assertTrue(
                    all(booked <= capacity for _, capacity, booked in capacity_rows)
                )
            engine.dispose()


if __name__ == "__main__":
    unittest.main()
