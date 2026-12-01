# Phase 2 Data Ingestion and Monitoring Implementation Record

## Scope

Phase 2 adds source ingestion boundaries, provenance-aware reconciliation,
freshness state, material event detection, and explicit Live/Test-isolated
monitoring primitives. It does not implement deterministic recovery services,
candidate ranking, agents, frontend integration, or paid OpenAI calls.

## Implemented boundaries

- [`backend/app/ingestion/adapters.py`](../../backend/app/ingestion/adapters.py)
  provides:
  - NOAA Aviation Weather Center METAR retrieval through HTTPX.
  - Explicit timeout and bounded retry behavior for retryable transport and
    server failures.
  - Local BTS CSV historical calibration import.
  - Source identity, version, observation time, raw payload, and provenance.
- [`backend/app/ingestion/reconciliation.py`](../../backend/app/ingestion/reconciliation.py)
  provides duplicate, conflicting-version, out-of-order, invalid-identity,
  fresh, and stale classification.
- [`backend/app/monitoring/scheduler.py`](../../backend/app/monitoring/scheduler.py)
  provides an explicit, single-process, mode-scoped scheduler primitive with
  60-second default intervals, start/pause controls, and overlap prevention.
  It never starts implicitly.
- [`backend/app/monitoring/events.py`](../../backend/app/monitoring/events.py)
  detects versioned material changes for delays, cancellations, weather
  restrictions, aircraft unavailability, crew shortages, missed connections,
  and resource shortages. Unchanged polls are suppressed.
- [`backend/app/monitoring/service.py`](../../backend/app/monitoring/service.py)
  persists raw ingestion records, source health, and traceable operational
  events using the existing Live/Test database engines.
- Phase 1 models now include ingestion records, source health, and monitoring
  job state while preserving the existing audit and snapshot boundaries.

## Source limitations

NOAA access is implemented as an adapter but was not called during local
validation. BTS is supported as a local historical calibration import and is
not treated as live operational truth. FAA SWIM and OpenSky remain explicitly
unavailable and unimplemented.

No application startup, health check, dashboard poll, or scheduled background
task automatically calls an external source. Offline behavior remains the
default.

## Validation evidence

- Phase 1 and Phase 2 backend tests: 15 passed.
- NOAA adapter parsing: passed with an HTTPX mock transport; no network call.
- BTS import: passed with a temporary local CSV.
- Reconciliation: passed for duplicate, conflicting, stale, and out-of-order
  records.
- Event detection: passed for material changes and unchanged-poll suppression.
- Persistence: passed for idempotent raw-record storage and snapshot-linked
  event storage.
- Scheduler: passed for explicit start/pause behavior and mode scoping.
- Python compilation: passed.
- No OpenAI calls were made.
- No live NOAA, BTS, FAA SWIM, or OpenSky requests were made.

## Deferred within later phases

- Full deterministic impact traversal and recovery candidate generation.
- Agent workflows and model-backed analysis.
- Frontend source-health/event APIs and SSE integration.
- Production process supervision and multi-process scheduler coordination.
- Additional BTS file formats and live source refresh orchestration.
