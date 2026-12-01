import tempfile
import unittest
from pathlib import Path

from backend.app.db.engines import create_engine_for
from backend.app.ingestion.workbook_reader import inspect_workbook, normalize_airport_code
from backend.app.models import (
    Airport,
    Flight,
    PassengerGroup,
    SourceRegistry,
    StagedWorkbookRow,
)
from backend.app.services.data_foundation import import_mci_workbook
from backend.app.schema import create_schema
from backend.app.simulation.generator import TARGETS, generate_network


class Phase1DataFoundationTest(unittest.TestCase):
    def test_normalization_preserves_ambiguity_boundary(self) -> None:
        self.assertEqual(normalize_airport_code("PhX"), ("PHX", "case-normalized"))
        self.assertEqual(normalize_airport_code("MDM"), (None, "ambiguous-airport-code"))
        self.assertEqual(normalize_airport_code("BOX"), (None, "ambiguous-airport-code"))

    def test_workbook_inventory_is_read_only_and_hashed(self) -> None:
        workbook = Path("docs/Southwest_MCI_Disruption_Recovery_Dataset.xlsx")
        report = inspect_workbook(workbook)
        self.assertEqual(report.sheets["Aircraft"], 67)
        self.assertTrue(report.file_hash)
        self.assertTrue(report.rows)

    def test_schema_is_created_for_both_environments(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            for environment in ("live", "test"):
                engine = create_engine_for(environment, Path(directory))
                create_schema(engine)
                with engine.connect() as connection:
                    self.assertTrue(
                        engine.dialect.has_table(connection, "state_snapshots")
                    )
                    for table in (
                        "operational_modes",
                        "itineraries",
                        "weather_observations",
                        "operational_events",
                        "analysis_runs",
                        "candidate_plans",
                        "rule_evaluations",
                        "recommendations",
                        "decisions",
                        "execution_tasks",
                        "audit_events",
                    ):
                        self.assertTrue(engine.dialect.has_table(connection, table))
                engine.dispose()

    def test_workbook_promotes_validated_rows_to_canonical_data(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            import_mci_workbook(
                Path("docs/Southwest_MCI_Disruption_Recovery_Dataset.xlsx"),
                root=root,
            )
            from sqlalchemy import select
            from sqlalchemy.orm import Session

            engine = create_engine_for("test", root)
            with Session(engine) as session:
                self.assertGreater(
                    len(session.scalars(select(Airport)).all()),
                    10,
                )
                self.assertGreater(len(session.scalars(select(Flight)).all()), 0)
                self.assertGreater(
                    len(session.scalars(select(PassengerGroup)).all()),
                    0,
                )
                staged = session.scalars(select(StagedWorkbookRow)).all()
                self.assertTrue(staged)
                self.assertTrue(any(row.row_status == "quarantined" for row in staged))
                self.assertTrue(
                    session.scalar(
                        select(SourceRegistry).where(
                            SourceRegistry.name == "FAA static airport reference"
                        )
                    )
                )
            engine.dispose()

    def test_generation_is_reproducible_and_hits_operational_targets(self) -> None:
        first = generate_network(seed=42, days=1)
        second = generate_network(seed=42, days=1)
        self.assertEqual(first, second)
        self.assertEqual(len(first.airports), TARGETS["airports"])
        self.assertEqual(len(first.aircraft), TARGETS["aircraft"])
        self.assertEqual(len(first.flights), TARGETS["flights_per_day"])
        self.assertEqual(len(first.crew), TARGETS["pilots"] + TARGETS["flight_attendants"])
        self.assertEqual(len(first.resources), TARGETS["hotels"] + TARGETS["transport_providers"])
        self.assertEqual(first.itinerary_count, TARGETS["itineraries_per_day"])


if __name__ == "__main__":
    unittest.main()
