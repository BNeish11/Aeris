import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.db.engines import create_engine_for
from backend.app.main import app
from backend.app.models import (
    AnalysisRun,
    AuditEvent,
    CandidatePlan,
    Decision,
    ExecutionTask,
    Flight,
    OperationalHealthScore,
    Recommendation,
    SimulatedMutation,
    StateSnapshot,
)
from backend.app.services.data_foundation import seed_environment
from backend.app.services.execution import (
    ConflictError,
    ValidationError,
    create_recommendation,
    decide_recommendation,
    execute_recommendation,
    send_to_department,
    update_task,
)


class Phase8ExecutionTest(unittest.TestCase):
    def test_approval_execution_health_audit_and_idempotency(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            seed_environment("test", root=root, seed=81, days=1)
            engine = create_engine_for("test", root)
            with Session(engine) as session:
                snapshot = session.scalar(select(StateSnapshot))
                flight = session.scalar(select(Flight))
                candidate = CandidatePlan(
                    id="candidate-phase8",
                    analysis_run_id="analysis-phase8",
                    status="eligible",
                    details={
                        "compliance_outcome": "Pass",
                        "compliance_facts": {
                            "aircraft_ready": True,
                            "crew_eligible": True,
                            "airport_permitted": True,
                            "passengers_accommodated": True,
                            "resources_fulfilled": True,
                            "approval_within_limit": True,
                        },
                        "simulated_effects": [{"entity_type": "flight", "entity_id": flight.id, "status": "operating"}],
                    },
                )
                session.add(AnalysisRun(id="analysis-phase8", environment="test", snapshot_id=snapshot.id, status="completed"))
                session.add(candidate)
                session.flush()
                recommendation = create_recommendation(session, candidate=candidate, environment="test", snapshot_id=snapshot.id)
                session.commit()

                decision = decide_recommendation(
                    session,
                    recommendation_id=recommendation.id,
                    outcome="approved",
                    actor="coo",
                    reason="Approve the eligible simulated recovery.",
                    expected_version=1,
                    idempotency_key="phase8-approve-81",
                )
                self.assertEqual(decision.outcome, "approved")
                session.commit()

                executed = execute_recommendation(
                    session,
                    recommendation_id=recommendation.id,
                    actor="coo",
                    reason="Execute the approved simulation.",
                    expected_version=1,
                    idempotency_key="phase8-execute-81",
                )
                session.commit()
                self.assertEqual(executed.status, "completed")
                self.assertEqual(session.get(Flight, flight.id).status, "operating")
                self.assertEqual(session.scalar(select(func.count()).select_from(SimulatedMutation)), 1)
                self.assertEqual(session.scalar(select(func.count()).select_from(OperationalHealthScore)), 1)
                self.assertGreaterEqual(session.scalar(select(func.count()).select_from(AuditEvent)), 3)

                replay = execute_recommendation(
                    session,
                    recommendation_id=recommendation.id,
                    actor="coo",
                    reason="Replay the same request.",
                    expected_version=1,
                    idempotency_key="phase8-execute-81",
                )
                self.assertEqual(replay.id, recommendation.id)
                self.assertEqual(session.scalar(select(func.count()).select_from(SimulatedMutation)), 1)

                with self.assertRaises(ConflictError):
                    execute_recommendation(
                        session,
                        recommendation_id=recommendation.id,
                        actor="coo",
                        reason="Attempt a second execution.",
                        expected_version=1,
                        idempotency_key="phase8-execute-81b",
                    )
            engine.dispose()

    def test_api_requires_coo_and_rejects_cross_environment_action(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            snapshot_id = seed_environment("test", root=root, seed=82, days=1)
            engine = create_engine_for("test", root)
            with Session(engine) as session:
                flight = session.scalar(select(Flight))
                candidate = CandidatePlan(
                    id="candidate-api-phase8",
                    analysis_run_id="analysis-api-phase8",
                    status="eligible",
                    details={
                        "compliance_outcome": "Pass",
                        "compliance_facts": {name: True for name in (
                            "aircraft_ready", "crew_eligible", "airport_permitted",
                            "passengers_accommodated", "resources_fulfilled", "approval_within_limit",
                        )},
                        "simulated_effects": [{"entity_type": "flight", "entity_id": flight.id, "status": "operating"}],
                    },
                )
                session.add(AnalysisRun(id="analysis-api-phase8", environment="test", snapshot_id=snapshot_id, status="completed"))
                session.add(candidate)
                session.flush()
                recommendation = create_recommendation(session, candidate=candidate, environment="test", snapshot_id=snapshot_id)
                session.commit()
                recommendation_id = recommendation.id
            engine.dispose()

            with patch("backend.app.api.dashboard.Path.cwd", return_value=root):
                with TestClient(app) as client:
                    self.assertEqual(client.post("/api/v1/auth/login", json={"username": "coo", "password": "aeris-demo"}).status_code, 200)
                    payload = {"environment": "test", "expected_version": 1, "idempotency_key": "api-approve-82", "reason": "Approve through the authenticated API."}
                    approved = client.post(f"/api/v1/recovery/{recommendation_id}/approve", json=payload)
                    self.assertEqual(approved.status_code, 200)
                    self.assertEqual(approved.json()["recommendation"]["status"], "approved")
                    cross_environment = client.post(f"/api/v1/recovery/{recommendation_id}/execute", json={**payload, "idempotency_key": "api-execute-cross-82", "environment": "live"})
                    self.assertIn(cross_environment.status_code, {404, 409, 503})
                    executed = client.post(f"/api/v1/recovery/{recommendation_id}/execute", json={**payload, "idempotency_key": "api-execute-82"})
                    self.assertEqual(executed.status_code, 200)
                    self.assertEqual(executed.json()["recommendation"]["status"], "completed")

    def test_compliance_gate_tasks_reset_and_live_isolation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            live_snapshot = seed_environment("live", root=root, seed=83, days=1)
            test_snapshot = seed_environment("test", root=root, seed=84, days=1)
            engine = create_engine_for("test", root)
            with Session(engine) as session:
                candidate = CandidatePlan(
                    id="candidate-blocked-phase8",
                    analysis_run_id="analysis-blocked-phase8",
                    status="eligible",
                    details={"compliance_facts": {"aircraft_ready": False}},
                )
                session.add(AnalysisRun(id="analysis-blocked-phase8", environment="test", snapshot_id=test_snapshot, status="completed"))
                session.add(candidate)
                session.flush()
                recommendation = create_recommendation(session, candidate=candidate, environment="test", snapshot_id=test_snapshot)
                session.commit()
                with self.assertRaises(ValidationError):
                    decide_recommendation(session, recommendation_id=recommendation.id, outcome="approved", actor="coo", reason="Try to approve a blocked plan.", expected_version=1, idempotency_key="blocked-approve-84")
                candidate.details["compliance_facts"] = {name: True for name in (
                    "aircraft_ready", "crew_eligible", "airport_permitted",
                    "passengers_accommodated", "resources_fulfilled", "approval_within_limit",
                )}
                candidate.status = "eligible"
                decision = decide_recommendation(session, recommendation_id=recommendation.id, outcome="approved", actor="coo", reason="Approve after revalidation.", expected_version=1, idempotency_key="task-approve-84")
                session.flush()
                tasks = send_to_department(session, recommendation_id=recommendation.id, actor="coo", reason="Assign simulated recovery work.", expected_version=1, idempotency_key="task-dispatch-84", department="network-operations")
                session.commit()
                self.assertEqual(decision.outcome, "approved")
                task = update_task(session, task_id=tasks[0].id, actor="coo", status="completed", evidence=("simulated-assignment-confirmed",))
                session.commit()
                self.assertEqual(task.progress, 100)
                self.assertEqual(session.scalar(select(func.count()).select_from(ExecutionTask)), 1)
                self.assertEqual(session.scalar(select(func.count()).select_from(Decision)), 2)
            engine.dispose()

            with patch("backend.app.api.dashboard.Path.cwd", return_value=root):
                with TestClient(app) as client:
                    client.post("/api/v1/auth/login", json={"username": "coo", "password": "aeris-demo"})
                    reset = client.post("/api/v1/scenarios/reset", json={"environment": "test", "seed": 85})
                    self.assertEqual(reset.status_code, 200)
                    self.assertTrue(reset.json()["audit_retained"])
            live_engine = create_engine_for("live", root)
            with Session(live_engine) as session:
                self.assertEqual(session.scalar(select(StateSnapshot).where(StateSnapshot.id == live_snapshot)).id, live_snapshot)
            live_engine.dispose()


if __name__ == "__main__":
    unittest.main()
