from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
from threading import Lock
from typing import Any


class ActivityLog:
    """Bounded in-memory log of workflow step metadata for live streaming.

    Entries carry metadata only (role, model, status, counts, tokens). Model
    reasoning is never recorded here.
    """

    def __init__(self, maxlen: int = 200) -> None:
        self._entries: deque[dict[str, Any]] = deque(maxlen=maxlen)
        self._sequence = 0
        self._lock = Lock()

    def record(self, environment: str, event: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            self._sequence += 1
            entry = {
                "seq": self._sequence,
                "environment": environment,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                **event,
            }
            self._entries.append(entry)
            return entry

    def since(self, environment: str, after_seq: int) -> list[dict[str, Any]]:
        with self._lock:
            return [
                entry
                for entry in self._entries
                if entry["environment"] == environment and entry["seq"] > after_seq
            ]


activity_log = ActivityLog()
