import asyncio
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.db.engines import create_engine_for
from backend.app.ingestion.adapters import BtsHistoricalImporter, NoaaWeatherAdapter, SourceRecord
from backend.app.ingestion.reconciliation import reconcile_records
from backend.app.models import IngestionRecord, OperationalEvent, StateSnapshot
from backend.app.monitoring.events import detect_material_events
from backend.app.monitoring.scheduler import MonitoringScheduler
from backend.app.monitoring.service import persist_events, persist_records
from backend.app.services.data_foundation import seed_environment


class Phase2MonitoringTest(unittest.TestCase):
    def test_noaa_adapter_parses_mocked_response_without_network(self) -> None:
        async def run() -> list[SourceRecord]:
            transport = httpx.MockTransport(
                lambda request: httpx.Response(
                    200,
                    json=[
                        {
                            "icaoId": "KMCI",
                            "obsTime": 1796100780,
                            "flight_category": "LIFR",
                        }
                    ],
                )
            )
            async with httpx.AsyncClient(
                transport=transport,
                base_url="https://example.test/api/data",
            ) as client:
                return await NoaaWeatherAdapter(client=client).fetch_metar(["KMCI"])

        records = asyncio.run(run())
        self.assertEqual(records[0].source_record_id, "KMCI")
        self.assertEqual(records[0].provenance_class, "public_live")

    def test_bts_import_is_historical_and_local(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bts.csv"
            path.write_text(
                "source_record_id,observation_time,ARR_DELAY\n"
                "flight-1,2026-11-01T10:00:00Z,12\n",
                encoding="utf-8",
            )
            records = BtsHistoricalImporter().read_csv(path)
        self.assertEqual(records[0].provenance_class, "historical_calibration")
        self.assertEqual(records[0].payload["ARR_DELAY"], "12")

    def test_reconciliation_handles_duplicates_conflicts_and_stale_data(self) -> None:
        observed = datetime(2026, 11, 30, 20, tzinfo=timezone.utc)
        record = SourceRecord("test", "one", "1", observed, {"status": "delayed"}, "test")
        duplicate = record
        conflict = SourceRecord("test", "one", "1", observed, {"status": "cancelled"}, "test")
        result = reconcile_records(
            [record, duplicate, conflict],
            now=observed + timedelta(hours=1),
            freshness_seconds=60,
        )
        self.assertEqual(len(result.accepted), 1)
        self.assertEqual(result.freshness["one"], "stale")
        self.assertEqual(
            {issue.status for issue in result.issues},
            {"duplicate", "conflict"},
        )

    def test_material_events_ignore_unchanged_polls(self) -> None:
        first = SourceRecord(
            "test",
            "flight-1",
            "1",
            datetime.now(timezone.utc),
            {"status": "delayed"},
            "test",
        )
        second = SourceRecord(
            "test",
            "flight-1",
            "2",
            datetime.now(timezone.utc),
            {"status": "cancelled"},
            "test",
        )
        self.assertEqual(len(detect_material_events([first])), 1)
        self.assertEqual(len(detect_material_events([first], {"flight-1": first})), 0)
        events = detect_material_events([second], {"flight-1": first})
        self.assertEqual(events[0].cause, "flight-cancellation")

    def test_persistence_is_idempotent_and_events_are_traceable(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            snapshot_id = seed_environment("test", root=root, seed=4, days=1)
            observed = datetime(2026, 11, 30, 20, tzinfo=timezone.utc)
            record = SourceRecord(
                "test-source",
                "flight-1",
                "1",
                observed,
                {"status": "delayed"},
                "test",
            )
            inserted, _ = persist_records(
                "test",
                [record],
                root=root,
                now=observed,
            )
            repeated, _ = persist_records(
                "test",
                [record],
                root=root,
                now=observed,
            )
            event = detect_material_events([record])[0]
            event_count = persist_events(
                "test",
                snapshot_id,
                (event,),
                root=root,
                detected_at=observed,
            )
            engine = create_engine_for("test", root)
            with Session(engine) as session:
                self.assertEqual(inserted, 1)
                self.assertEqual(repeated, 0)
                self.assertEqual(event_count, 1)
                self.assertEqual(
                    session.scalar(select(func.count()).select_from(IngestionRecord)),
                    1,
                )
                stored = session.scalar(select(OperationalEvent))
                self.assertEqual(stored.snapshot_id, snapshot_id)
            engine.dispose()


class Phase2SchedulerTest(unittest.IsolatedAsyncioTestCase):
    async def test_scheduler_is_explicit_and_mode_scoped(self) -> None:
        scheduler = MonitoringScheduler()
        calls: list[str] = []

        async def fetch() -> list[SourceRecord]:
            calls.append("called")
            return []

        scheduler.register("test", "source", fetch)
        self.assertEqual(await scheduler.run_once("test", "source"), [])
        self.assertEqual(calls, [])
        scheduler.start("test", "source")
        await scheduler.run_once("test", "source")
        self.assertEqual(calls, ["called"])
        scheduler.pause("test", "source")
        await scheduler.run_once("test", "source")
        self.assertEqual(calls, ["called"])
