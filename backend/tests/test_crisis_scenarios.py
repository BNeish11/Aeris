import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services.data_foundation import CRISIS_SCENARIOS

SEED = 20261130


class CrisisScenarioApiTest(unittest.TestCase):
    def test_every_crisis_scenario_reaches_a_structured_outcome(self) -> None:
        outcomes: dict[str, dict[str, object]] = {}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch("backend.app.api.dashboard.Path.cwd", return_value=root):
                with TestClient(app) as client:
                    for key in CRISIS_SCENARIOS:
                        with self.subTest(scenario=key):
                            reset = client.post(
                                "/api/v1/scenarios/reset",
                                json={"environment": "test", "seed": SEED, "scenario": key},
                            )
                            self.assertEqual(reset.status_code, 200, reset.text)
                            self.assertEqual(reset.json()["scenario"], key)

                            candidate_id = f"test-candidate-{key}-{SEED}"
                            analysis = client.post(
                                "/api/v1/recovery/request-analysis",
                                json={
                                    "environment": "test",
                                    "candidate_id": candidate_id,
                                    "reason": f"Crisis test: {key}",
                                },
                            )
                            self.assertNotEqual(analysis.status_code, 500, analysis.text)
                            outcome: dict[str, object] = {"analysis": analysis.status_code}
                            if analysis.status_code != 200:
                                outcome["analysis_error"] = analysis.json()
                                outcomes[key] = outcome
                                continue

                            recommendation = analysis.json()["recommendation"]
                            rec_id = recommendation["id"]
                            outcome["analysis_status"] = recommendation.get("status")
                            approve = client.post(
                                f"/api/v1/recovery/{rec_id}/approve",
                                json={
                                    "environment": "test",
                                    "expected_version": recommendation.get("version", 1),
                                    "idempotency_key": uuid.uuid4().hex,
                                    "reason": "Crisis test approval",
                                },
                            )
                            self.assertNotEqual(approve.status_code, 500, approve.text)
                            outcome["approve"] = approve.status_code
                            if approve.status_code != 200:
                                outcome["approve_error"] = approve.json()
                                outcomes[key] = outcome
                                continue

                            approved = approve.json()["recommendation"]
                            execute = client.post(
                                f"/api/v1/recovery/{rec_id}/execute",
                                json={
                                    "environment": "test",
                                    "expected_version": approved.get("version", 1),
                                    "idempotency_key": uuid.uuid4().hex,
                                    "reason": "Crisis test execution",
                                },
                            )
                            self.assertNotEqual(execute.status_code, 500, execute.text)
                            outcome["execute"] = execute.status_code
                            if execute.status_code != 200:
                                outcome["execute_error"] = execute.json()
                            outcomes[key] = outcome

        print("\nCrisis scenario outcomes:", outcomes)
        self.assertEqual(set(outcomes), set(CRISIS_SCENARIOS))


if __name__ == "__main__":
    unittest.main()
