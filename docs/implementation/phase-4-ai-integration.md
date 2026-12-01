# Phase 4 AI Agent Integration

## Scope

Phase 4 adds typed AI workflow contracts, immutable read-only tools, an
explicit offline-first workflow controller, approved Agents SDK configuration,
and workflow/agent/tool telemetry. It does not implement compliance, scoring,
ranking, approvals, execution, frontend integration, or autonomous operations.

## Implemented boundaries

- [`backend/app/agents/contracts.py`](../../backend/app/agents/contracts.py)
  defines immutable `EventContext` plus structured impact, candidate-review,
  recommendation, and workflow-input contracts.
- [`backend/app/agents/readonly_tools.py`](../../backend/app/agents/readonly_tools.py)
  validates event, snapshot, mode, version, and candidate scope before exposing
  read-only operational queries. It has no arbitrary SQL, filesystem, external
  call, or mutation interface.
- [`backend/app/agents/factory.py`](../../backend/app/agents/factory.py)
  preserves the approved three-agent model/reasoning configuration and builds
  Agents SDK agents without making requests.
- [`backend/app/workflows/ai_controller.py`](../../backend/app/workflows/ai_controller.py)
  implements an explicit offline controller with duplicate suppression,
  immutable context validation, zero model calls, non-executable output, and
  the 15-call reservation boundary.
- Phase 4 telemetry models persist workflow runs, role runs, tool invocations,
  status, timing, usage, errors, and evidence IDs.

## Offline behavior

Offline mode is the only mode exercised by local validation. It uses the same
typed contract and read-only tool boundary, labels output as deterministic
offline rehearsal, makes zero model calls, and cannot mark recommendations
executable.

The approved active models remain:

- `gpt-6.1-terra`, medium reasoning.
- `gpt-6-luna`, low reasoning.
- `gpt-6.2-sol`, medium reasoning.

No active inference or external API call was made during Phase 4
implementation.

## Validation evidence

- Phase 1–4 backend tests: 23 passed.
- Contract/context validation and cross-snapshot rejection: passed.
- Offline workflow sequencing and duplicate suppression: passed.
- Agents SDK factory construction: passed without network access.
- Non-executable recommendation and zero-call telemetry: passed.
- Python compilation: passed.
- No OpenAI calls were made.
- No external source calls were made.

## Deferred

- Authorized active-mode inference smoke tests.
- Compliance and independent rule validation.
- Candidate scoring/ranking.
- Human approval and simulated execution.
- Frontend/API integration.
