# AERIS Phase 5 — Compliance and Scoring

## Scope

Phase 5 adds independent, deterministic compliance evaluation, recovery
strategy scoring, candidate ranking, and operational health scoring on the
Phase 1–4 snapshot foundation. It does not add approvals, simulated
execution, frontend work, or autonomous operations.

## Implemented boundaries

- [`backend/app/services/compliance_scoring.py`](../../backend/app/services/compliance_scoring.py)
  provides:
  - Versioned educational rules for aircraft/maintenance, crew duty and
    qualification, airport/airspace, passenger obligations, resources, and
    approval limits.
  - Independent `Pass`, `Block`, and `Review` evaluation with persisted rule
    facts, reasons, remediation, evidence, and version.
  - Mandatory failure precedence (`Block`) over unresolved information
    (`Review`); only `Pass` candidates become eligible.
  - Recovery scoring with the approved
    `0.25N + 0.25P + 0.20R + 0.15C + 0.15T` weights, bounded 0–100
    dimensions, deterministic cost/time normalization, and stable ranking.
  - Separate six-area operational health scoring and persistence.
- [`backend/app/models.py`](../../backend/app/models.py) now stores rule
  metadata/evaluations and health score snapshots.
- [`backend/alembic/versions/0002_phase5_compliance_scoring.py`](../../backend/alembic/versions/0002_phase5_compliance_scoring.py)
  provides the incremental schema revision.

## Confirmed scoring conventions

- Acceptable flight: operating and no more than 15 minutes delayed.
- Measurement: mode-scoped snapshot interval and scenario horizon.
- Network denominator: deduplicated scheduled flight IDs counted once.
- Unlike resource types remain separate; no cross-type substitution is
  inferred.
- Zero demand is 100 only when readiness is verified; otherwise incomplete.
- Cost/time: scenario benchmark scores 100 at or better than benchmark and
  declines deterministically to 0 at 2x benchmark.

These are documented MVP conventions, not official airline or legal standards.
Rules are educational checks and do not claim regulatory certification.

## Operational health

The six ratios are flight operations, aircraft and maintenance, crew
operations, passenger operations, airport/airspace, and recovery resources.
The score is `H = (F + A + C + P + W + R) / 6`, with `Healthy >= 85`,
`Degraded >= 60 and < 85`, and `Critical < 60`. Required unknown or stale
information produces an incomplete result rather than assumed health. Previous
score, trend, area numerators/denominators, evidence, snapshot, mode, and
formula version are persisted.

## Validation evidence

- Full backend regression suite: 29 tests passed.
- Python compilation: passed.
- `pip check`: `No broken requirements found.`
- Tests cover compliance precedence, unknown handling, score bounds, eligible
  ranking, health thresholds, incomplete data, and health persistence.
- Alembic head inspection passed (`0002_phase5_compliance_scoring`). Upgrade
  execution was not run because the environment permission guard requires an
  explicitly identified database target before creating or modifying a
  database.
- No OpenAI calls, external data calls, commits, or pushes were made.

## Deferred

- Human approval and simulated execution remain Phase 8.
- Frontend presentation remains Phases 6–7.
- Official regulatory/legal certification is out of scope.
