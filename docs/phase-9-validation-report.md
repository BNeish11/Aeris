# Phase 9 Validation Report

## Scope and decision boundary

Phase 9 validation covered the approved local MVP workflow using synthetic data,
offline AI mode, isolated Test-mode fixtures, and deterministic browser API
fixtures. No active model request, external operational-source request, paid
API call, commit, or push was made.

## Passed checks

| Area | Evidence | Result |
| --- | --- | --- |
| Backend discovery | `python -m unittest discover -s backend\\tests -p "test_*.py"` | 35 passed |
| Python integrity | `python -m compileall -q backend`; `pip check` | Passed |
| Migration replay | Fresh isolated SQLite upgrade through `0003_phase8_execution_audit`; current and heads agree; foreign-key violations: 0 | Passed |
| Frontend unit tests | `npm test` | 4 passed |
| Frontend quality | `npm run lint`; `npm run build` | Passed |
| Browser workflow | `npm run test:e2e` | 2 passed |

The browser suite exercised nine-tab navigation, persistent shell and collapse,
command preview and confirmation gating, explicit empty data, and explicit
overview error handling with retry completion. A 1440px screenshot was
captured during the run for visual review and then removed as generated output.

Backend tests cover monitoring and reconciliation, deterministic feasibility and
impact calculations, offline workflow sequencing and duplicate suppression,
compliance and recovery scoring, authenticated dashboard reads, gated and
idempotent simulated execution, audit records, and Live/Test isolation.

## Corrected defects

- Added `backend/tests/__init__.py` so standard unittest discovery finds the
  backend suite.
- Made Phase 5 and Phase 8 migrations inspect existing SQLite schema objects
  before adding columns, tables, and indexes. This fixes fresh upgrades when
  the Phase 1 metadata already contains later-phase objects.
- Added a Playwright Chromium project and `--bypass-lock` support for local
  validation, installed the committed browser test dependency, and corrected
  fixture and locator behavior exposed by the browser run.
- Documented `npm run test:e2e` and the offline rehearsal boundary in the root
  README.

## Controlled active API smoke

The authorized smoke used one synthetic Test-environment disruption with fixed
seed `20261201`, one eligible candidate (`candidate-active-smoke-1`), and the
approved role configuration:

| Role | Model | Reasoning |
| --- | --- | --- |
| Recovery Orchestrator | `gpt-6.1-terra` | medium |
| Disruption Intelligence Agent | `gpt-6-luna` | low |
| Recovery Strategy Agent | `gpt-6.2-sol` | medium |

The run used exactly three calls, one per role, with `max_turns=1`, tracing
disabled, `AsyncOpenAI(timeout=30, max_retries=0)`, no fallback models, and a
100-second workflow ceiling. The workflow limit remained 15 calls. The exact
preflight prompt was 308 characters; the observed request usage, including SDK
instructions and schemas, was 744 input tokens and 632 output tokens.

| Role | Input | Output | Estimated cost |
| --- | ---: | ---: | ---: |
| Recovery Orchestrator | 256 | 307 | `$0.001791` |
| Disruption Intelligence Agent | 256 | 184 | `$0.0001176` |
| Recovery Strategy Agent | 232 | 141 | `$0.001874` |
| **Total** | **744** | **632** | **`$0.0037826`** |

The maximum projected cost using the observed role input sizes and the bounded
500-token output ceiling was `$0.0084956`, below the `$0.10` stop threshold.
The estimate uses the verified Phase 0 short-context rates and is not a
provider invoice.

The workflow completed in 18.565 seconds. All three structured role outputs
were persisted with status `completed`; the deterministic `deterministic_facts`
tool was persisted with evidence IDs `synthetic-scenario` and `F00000`; the
candidate ID remained consistent through the strategy output; and no
`simulated_mutations` rows were created. The consolidated result had
`execution_mode=active`, `executable=false`, and explicitly required verified
evidence contents and review-gate results before any action.

The first local runner attempt failed while loading `.env` from stdin before
creating a provider request; it consumed zero model calls. The rerun used an
explicit `.env` path and completed the single authorized workflow.

## Remaining limitations

- No live provider or external operational-source behavior is validated here.
- No production deployment, browser matrix, screen-reader audit, or formal
  accessibility certification was performed.
- The nine screens are implemented as a navigable MVP shell; empty fixtures do
  not demonstrate populated operational outcomes.
- The repository has no separately named Phase 9 scenario test module; the
  scenario evidence is distributed across phase tests and the browser suite.
- No additional paid smoke tests were run after the authorized workflow.

## Demonstration readiness

The local offline demonstration is ready for review with Test mode, the
`coo` / `aeris-demo` demo account, deterministic fixtures, and Scenario Lab
reset behavior. It must be presented as an educational synthetic-data
decision-support MVP and not as authorization for real airline operations,
certified compliance, or measured airline improvement.