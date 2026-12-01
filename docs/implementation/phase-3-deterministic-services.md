# Phase 3 Deterministic Operational Services

## Scope

Phase 3 adds deterministic, snapshot-scoped operational analysis on the Phase
1 database and Phase 2 event/provenance foundation. It does not implement AI
workflows, compliance enforcement, scoring/ranking, approvals, execution,
frontend integration, or external calls. Candidate plans are explicitly
non-executable.

## Implemented services

- [`backend/app/services/deterministic.py`](../../backend/app/services/deterministic.py)
  provides:
  - Aircraft rotation and itinerary dependency graph construction.
  - Cycle-safe downstream traversal.
  - Aircraft type, location, maintenance, turnaround, and next-leg checks.
  - Crew role, assignment, duty-input, and overlap checks.
  - Passenger and connecting-passenger impact calculations with later-flight
    capacity.
  - Resource allocation with capacity conservation and documented-rate cost
    calculation.
  - Distinct rotation-restoration, passenger-protection, and lower-cost
    candidate plans.
  - Idempotent candidate persistence linked to an analysis run.

Missing facts produce `Review` or explicit unknown outcomes. Capacity and
resource overcommit produces `Block`. No service invents resources or
performs operational actions.

## Validation evidence

- Phase 1, Phase 2, and Phase 3 backend tests: 20 passed.
- Dependency graph traversal and cycle protection: passed.
- Aircraft and crew feasibility checks: passed.
- Passenger/capacity and resource-allocation checks: passed.
- Candidate distinctness, repeatability, non-executable status, and
  idempotent persistence: passed.
- Python compilation: passed.
- No OpenAI calls or external source calls were made.

## Deferred

- Compliance/rule evaluation and approval gates.
- Candidate scoring and ranking.
- AI workflow orchestration.
- Simulated execution and progress updates.
- Frontend/API integration.
