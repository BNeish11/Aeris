import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services.data_foundation import seed_environment


class Phase7DashboardApiTest(unittest.TestCase):
    def test_authenticated_dashboard_reads_are_mode_scoped(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            live_snapshot = seed_environment("live", root=root, seed=71, days=1)
            test_snapshot = seed_environment("test", root=root, seed=72, days=1)
            with patch("backend.app.api.dashboard.Path.cwd", return_value=root):
                with TestClient(app) as client:
                    login = client.post(
                        "/api/v1/auth/login",
                        json={"username": "coo", "password": "aeris-demo"},
                    )
                    self.assertEqual(login.status_code, 200)
                    session = client.get("/api/v1/auth/session")
                    self.assertEqual(session.json()["authenticated"], True)

                    overview = client.get("/api/v1/overview?environment=test")
                    self.assertEqual(overview.status_code, 200)
                    self.assertEqual(overview.json()["meta"]["snapshot_id"], test_snapshot)
                    self.assertNotEqual(overview.json()["meta"]["snapshot_id"], live_snapshot)

                    flights = client.get("/api/v1/operations/flights?environment=live")
                    self.assertEqual(flights.status_code, 200)
                    self.assertEqual(flights.json()["meta"]["environment"], "live")
                    self.assertGreater(flights.json()["data"]["total"], 0)

    def test_preview_and_event_stream_are_read_only(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            seed_environment("test", root=root, seed=73, days=1)
            with patch("backend.app.api.dashboard.Path.cwd", return_value=root):
                with TestClient(app) as client:
                    client.post(
                        "/api/v1/auth/login",
                        json={"username": "coo", "password": "aeris-demo"},
                    )
                    preview = client.post(
                        "/api/v1/commands/preview",
                        json={"environment": "test", "text": "approve candidate-1"},
                    )
                    self.assertEqual(preview.status_code, 200)
                    self.assertTrue(preview.json()["requires_confirmation"])
                    self.assertFalse(preview.json()["executable"])

                    events = client.get("/api/v1/system/events?environment=test")
                    self.assertEqual(events.status_code, 200)
                    self.assertIn("heartbeat", events.text)

    def test_dashboard_requires_session_and_reports_unseeded_data(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch("backend.app.api.dashboard.Path.cwd", return_value=root):
                with TestClient(app) as client:
                    self.assertEqual(client.get("/api/v1/overview?environment=test").status_code, 401)
                    client.post(
                        "/api/v1/auth/login",
                        json={"username": "coo", "password": "aeris-demo"},
                    )
                    self.assertEqual(client.get("/api/v1/overview?environment=test").status_code, 503)


if __name__ == "__main__":
    unittest.main()
