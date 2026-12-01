from __future__ import annotations

import asyncio
import csv
import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx


class SourceAdapterError(RuntimeError):
    """Raised when a source cannot produce a valid response."""


@dataclass(frozen=True)
class SourceRecord:
    source_name: str
    source_record_id: str
    source_version: str
    observed_at: datetime
    payload: dict[str, Any]
    provenance_class: str

    @property
    def content_hash(self) -> str:
        encoded = json.dumps(self.payload, sort_keys=True, separators=(",", ":")).encode()
        return hashlib.sha256(encoded).hexdigest()


def _parse_timestamp(value: Any, fallback: datetime) -> datetime:
    if not value:
        return fallback
    if isinstance(value, (int, float)) or str(value).isdigit():
        return datetime.fromtimestamp(float(value), tz=timezone.utc)
    if isinstance(value, datetime):
        parsed = value
    else:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


class NoaaWeatherAdapter:
    """Read-only NOAA Aviation Weather Center adapter."""

    source_name = "noaa-aviation-weather"
    base_url = "https://aviationweather.gov/api/data"

    def __init__(
        self,
        client: httpx.AsyncClient | None = None,
        timeout_seconds: float = 10.0,
        max_attempts: int = 2,
    ) -> None:
        if max_attempts < 1:
            raise ValueError("max_attempts must be positive")
        self.client = client
        self.timeout_seconds = timeout_seconds
        self.max_attempts = max_attempts

    async def fetch_metar(
        self,
        airports: list[str],
        *,
        now: datetime | None = None,
    ) -> list[SourceRecord]:
        if not airports:
            return []
        request_time = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        params = {"ids": ",".join(airports), "format": "json"}
        response = await self._get("/metar", params=params)
        if not isinstance(response, list):
            raise SourceAdapterError("NOAA METAR response was not a JSON list")
        records: list[SourceRecord] = []
        for item in response:
            if not isinstance(item, dict) or not item.get("icaoId"):
                continue
            observed_at = _parse_timestamp(item.get("obsTime"), request_time)
            version = observed_at.isoformat()
            records.append(
                SourceRecord(
                    self.source_name,
                    str(item["icaoId"]),
                    version,
                    observed_at,
                    item,
                    "public_live",
                )
            )
        return records

    async def _get(self, path: str, *, params: dict[str, str]) -> Any:
        owns_client = self.client is None
        client = self.client or httpx.AsyncClient(
            base_url=self.base_url,
            timeout=self.timeout_seconds,
        )
        try:
            for attempt in range(self.max_attempts):
                try:
                    response = await client.get(path, params=params)
                    if response.status_code >= 500 and attempt + 1 < self.max_attempts:
                        await asyncio.sleep(0)
                        continue
                    response.raise_for_status()
                    return response.json()
                except (httpx.TimeoutException, httpx.TransportError) as exc:
                    if attempt + 1 == self.max_attempts:
                        raise SourceAdapterError(f"NOAA request failed: {exc}") from exc
            raise SourceAdapterError("NOAA request exhausted retry budget")
        except httpx.HTTPStatusError as exc:
            raise SourceAdapterError(
                f"NOAA request returned HTTP {exc.response.status_code}"
            ) from exc
        finally:
            if owns_client:
                await client.aclose()


class BtsHistoricalImporter:
    """Import a local BTS extract as historical calibration records."""

    source_name = "bts-historical"

    def read_csv(self, path: Path) -> list[SourceRecord]:
        records: list[SourceRecord] = []
        with path.open(newline="", encoding="utf-8-sig") as handle:
            for row_number, row in enumerate(csv.DictReader(handle), start=2):
                records.append(self._record(row, row_number))
        return records

    def _record(self, row: dict[str, str], row_number: int) -> SourceRecord:
        received = datetime.now(timezone.utc)
        observed = _parse_timestamp(
            row.get("observation_time") or row.get("FL_DATE"),
            received,
        )
        source_id = row.get("source_record_id") or row.get("FL_NUM") or str(row_number)
        return SourceRecord(
            self.source_name,
            str(source_id),
            str(row.get("source_version") or observed.date()),
            observed,
            dict(row),
            "historical_calibration",
        )
