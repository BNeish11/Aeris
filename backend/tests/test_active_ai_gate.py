import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.config import settings
from backend.app.main import app


class ActiveAnalysisGateTests(unittest.TestCase):
    """Refusals return before any database or model access."""

    def setUp(self) -> None:
        self.client = TestClient(app)
        self.body = {"environment": "test", "event_id": "event-1", "approve_model_calls": True}

    def test_offline_mode_refuses_model_calls(self) -> None:
        with patch.object(settings, "ai_execution_mode", "offline"):
            response = self.client.post("/api/v1/ai/workflows/active", json=self.body)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["detail"], "ai_execution_mode_offline")

    def test_active_mode_requires_explicit_approval(self) -> None:
        body = {**self.body, "approve_model_calls": False}
        with patch.object(settings, "ai_execution_mode", "active"):
            response = self.client.post("/api/v1/ai/workflows/active", json=body)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["detail"], "model_calls_not_approved")

    def test_active_mode_requires_server_side_key(self) -> None:
        with patch.object(settings, "ai_execution_mode", "active"), patch.object(
            settings, "openai_api_key", None
        ):
            response = self.client.post("/api/v1/ai/workflows/active", json=self.body)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"], "openai_api_key_missing")


if __name__ == "__main__":
    unittest.main()
