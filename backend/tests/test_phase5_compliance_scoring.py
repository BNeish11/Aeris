import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.db.engines import create_engine_for
from backend.app.models import AnalysisRun, CandidatePlan, OperationalHealthScore, StateSnapshot
from backend.app.services.compliance_scoring import (
    calculate_health,
    evaluate_candidate,
    persist_health,
    persist_candidate_score,
    rank_eligible,
    score_candidate,
)
from backend.app.services.data_foundation import seed_environment


class Phase5ComplianceScoringTest(unittest.TestCase):
    def test_compliance_precedence_and_unknowns_are_independent(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            seed_environment("test", root=root, seed=41, days=1)
            engine = create_engine_for("test", root)
            with Session(engine) as session:
                snapshot_id = session.scalar(select(StateSnapshot)).id
                session.add(AnalysisRun(
                    id="analysis-41", environment="test",
                    snapshot_id=snapshot_id, status="completed",
                ))
                candidate = CandidatePlan(
                    id="candidate-5", analysis_run_id="analysis-41",
                    status="eligible", details={},
                )
                session.add(candidate)
                session.flush()
                result = evaluate_candidate(
                    session, candidate,
                    facts={
                        "aircraft_ready": True, "crew_eligible": None,
                        "airport_permitted": True, "passengers_accommodated": True,
                        "resources_fulfilled": True, "approval_within_limit": False,
                    },
                )
                self.assertEqual(result.outcome, "Block")
                self.assertEqual(candidate.status, "block")
                self.assertEqual(len(result.evaluations), 6)
                session.commit()
            engine.dispose()

    def test_score_bounds_and_weights(self) -> None:
        result = score_candidate(
            raw={
                "restored_flights": 8, "protected_downstream": 2,
                "network_denominator": 10, "accommodated_passengers": 90,
                "affected_passengers": 100, "fulfilled_resource_units": 10,
                "required_resource_units": 10, "cost": 100, "duration": 10,
            },
            cost_benchmark=Decimal("100"), time_benchmark=Decimal("10"),
        )
        self.assertEqual(result.dimensions["N"], Decimal("100"))
        self.assertEqual(result.dimensions["P"], Decimal("90"))
        self.assertGreaterEqual(result.score, 0)
        self.assertLessEqual(result.score, 100)
        candidate = CandidatePlan(
            id="candidate-score", analysis_run_id="analysis-score",
            status="eligible", details={"compliance_outcome": "Pass"},
        )
        persist_candidate_score(candidate, result)
        self.assertEqual(candidate.details["score_version"], "phase5-score-1")
        blocked = CandidatePlan(
            id="candidate-blocked", analysis_run_id="analysis-score",
            status="block", details={"compliance_outcome": "Block"},
        )
        self.assertEqual(rank_eligible([(candidate, result), (blocked, result)]), [(candidate, result)])

    def test_health_boundaries_unknowns_and_persistence(self) -> None:
        areas = {name: (85, 100, True) for name in ("F", "A", "C", "P", "W", "R")}
        result = calculate_health(areas)
        self.assertEqual(result.status, "Healthy")
        degraded = calculate_health({name: (60, 100, True) for name in areas})
        self.assertEqual(degraded.status, "Degraded")
        incomplete = calculate_health({**areas, "W": (0, 0, False)})
        self.assertFalse(incomplete.complete)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            seed_environment("test", root=root, seed=42, days=1)
            engine = create_engine_for("test", root)
            with Session(engine) as session:
                snapshot_id = session.scalar(select(StateSnapshot)).id
                row = persist_health(
                    session, environment="test", snapshot_id=snapshot_id,
                    measurement_window="scenario", result=result,
                )
                session.commit()
                self.assertEqual(session.get(OperationalHealthScore, row.id).status, "Healthy")
            engine.dispose()


if __name__ == "__main__":
    unittest.main()
