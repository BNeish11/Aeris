from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Awaitable, Callable

from backend.app.ingestion.adapters import SourceRecord


FetchRecords = Callable[[], Awaitable[list[SourceRecord]]]


@dataclass
class MonitoringJobState:
    environment: str
    source_name: str
    interval_seconds: int = 60
    status: str = "paused"
    last_started_at: datetime | None = None
    last_finished_at: datetime | None = None
    last_error: str | None = None


class MonitoringScheduler:
    """Explicit, single-process scheduler primitive; it never starts implicitly."""

    def __init__(self, *, clock: Callable[[], datetime] | None = None) -> None:
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._fetchers: dict[str, FetchRecords] = {}
        self._jobs: dict[str, MonitoringJobState] = {}
        self._active: set[str] = set()
        self._lock = asyncio.Lock()

    def register(
        self,
        environment: str,
        source_name: str,
        fetcher: FetchRecords,
        *,
        interval_seconds: int = 60,
    ) -> MonitoringJobState:
        if environment not in {"live", "test"}:
            raise ValueError("environment must be 'live' or 'test'")
        if interval_seconds <= 0:
            raise ValueError("interval_seconds must be positive")
        key = self._key(environment, source_name)
        self._fetchers[key] = fetcher
        state = MonitoringJobState(environment, source_name, interval_seconds)
        self._jobs[key] = state
        return state

    def start(self, environment: str, source_name: str) -> None:
        self._jobs[self._key(environment, source_name)].status = "running"

    def resume(self, environment: str, source_name: str) -> None:
        self.start(environment, source_name)

    def pause(self, environment: str, source_name: str) -> None:
        self._jobs[self._key(environment, source_name)].status = "paused"

    def status(self, environment: str, source_name: str) -> MonitoringJobState:
        return self._jobs[self._key(environment, source_name)]

    async def run_once(self, environment: str, source_name: str) -> list[SourceRecord]:
        key = self._key(environment, source_name)
        state = self._jobs[key]
        if state.status != "running":
            return []
        now = self._clock()
        if (
            state.last_finished_at is not None
            and now - state.last_finished_at
            < timedelta(seconds=state.interval_seconds)
        ):
            return []
        async with self._lock:
            if key in self._active:
                return []
            self._active.add(key)
        state.last_started_at = now
        try:
            records = await self._fetchers[key]()
            state.last_error = None
            return records
        except Exception as exc:
            state.last_error = str(exc)
            raise
        finally:
            state.last_finished_at = self._clock()
            self._active.discard(key)

    @staticmethod
    def _key(environment: str, source_name: str) -> str:
        if environment not in {"live", "test"}:
            raise ValueError("environment must be 'live' or 'test'")
        return f"{environment}:{source_name}"
