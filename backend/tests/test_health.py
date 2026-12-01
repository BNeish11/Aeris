import unittest

from fastapi.testclient import TestClient

from backend.app.main import app


class HealthEndpointTest(unittest.TestCase):
    def test_health_response_is_offline_phase_zero(self) -> None:
        with TestClient(app) as client:
            response = client.get("/api/v1/system/health")

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(
            set(payload),
            {
                "service",
                "version",
                "status",
                "phase",
                "ai_execution_mode",
                "timestamp",
            },
        )
        self.assertEqual(payload["service"], "AERIS API")
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["phase"], "0-bootstrap")
        self.assertEqual(payload["ai_execution_mode"], "offline")
        self.assertIsInstance(payload["timestamp"], str)


if __name__ == "__main__":
    unittest.main()
