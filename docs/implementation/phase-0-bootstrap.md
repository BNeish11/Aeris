# Phase 0 Bootstrap and Verification Record

## Scope

Phase 0 establishes the local development foundation and verifies the approved
design and API connectivity boundaries. It does not implement operational data,
database migrations, monitoring, recovery logic, operational agents,
compliance/scoring, dashboard tabs, approvals, or simulation.

## Verified development environment

- Git `2.53.0.windows.2`
- Python `3.12.10` in `.venv`
- Node.js `v24.15.0`
- npm `11.12.1`
- SQLite available through the Python interpreter
- FastAPI health endpoint and local CORS behavior
- Frontend TypeScript/Vite production build

Backend dependencies are pinned in
[`backend/requirements.txt`](../../backend/requirements.txt):

```text
fastapi==0.115.12
httpx==0.28.1
openai==2.44.0
openai-agents==0.6.9
pydantic-settings==2.16.3
uvicorn==0.55.0
```

The frontend dependencies and lockfile are managed in
[`frontend/package.json`](../../frontend/package.json) and
[`frontend/package-lock.json`](../../frontend/package-lock.json).

## Figma MCP verification

The official Figma MCP server was available and authenticated in both Plan Mode
and Agent Mode. The verified file is `QYTQaRKOssUEyqbEAADA76`, with one
retrievable page (`Page 1`) and the Overview frame at node `3:5`.

The Overview design context and screenshot were retrieved. The available
specification evidence included:

- dark dashboard color palette and typography treatments;
- frame, sidebar, content-area, and card layout dimensions;
- component hierarchy, navigation grouping, and spacing relationships;
- sidebar navigation labels for Overview, Operations, Disruptions, Recovery,
  Progress, Scenario Lab, Analytics, Activity & Audit, and Settings.

Only Overview was independently retrievable as a design frame. The other eight
planned screens were verified as navigation entries, not as independently
retrievable frames. Variable definitions and Code Connect mappings were not
exposed by the MCP responses. Figma is therefore a visual reference, not
production-ready source code or a source of operational requirements.

The mockup contains placeholder/navigation-oriented content and does not
establish the approved operational architecture, data contracts, safety gates,
audit behavior, or consequential workflow requirements. Those remain governed
by the master architecture and must not be inferred from absent frames or
placeholder values.

## OpenAI verification

The local `.env` was created from `.env.example`, remains ignored and
untracked, and contains the developer-managed API key. Keys must stay
server-side, must never be logged or displayed, and must be entered only in
the local `.env` file. `AI_EXECUTION_MODE=offline` remains the application
default.

The account-authenticated Models API confirmed availability of:

- `gpt-6.1-terra` for the Recovery Orchestrator, medium reasoning;
- `gpt-6-luna` for the Disruption Intelligence Agent, low reasoning;
- `gpt-6.2-sol` for the Recovery Strategy Agent, medium reasoning.

### SDK compatibility correction

The initial combination of `openai==2.54.0` and
`openai-agents==0.6.9` failed locally before transport with:

```text
pydantic_core._pydantic_core.ValidationError: 1 validation error for InputTokensDetails
cache_write_tokens
  Field required [type=missing, input_value={'cached_tokens': 0}, input_type=dict]
```

The Agents SDK constructed `InputTokensDetails(cached_tokens=0)` while the
newer OpenAI SDK required `cache_write_tokens`. This behavioral incompatibility
was not detected by `pip check`. The smallest approved correction was pinning
the OpenAI SDK to `2.44.0` while retaining Agents SDK `0.6.9`, after which
local no-network validation passed.

### Inference verification

Three sequential, explicitly authorized requests were completed with no
automatic retries or fallback models. Each used the Responses interface,
`AsyncOpenAI`, a 30-second timeout, `max_retries=0`, tracing disabled,
`max_turns=1`, `max_tokens=500`, and the prompt
`Return exactly: AERIS_OK`.

| Role | Model | Reasoning | Response | Input | Output | Total | Duration | HTTP requests | Estimated cost |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|
| Recovery Orchestrator | `gpt-6.1-terra` | medium | `AERIS_OK` | 24 | 8 | 32 | 3.561 s | 1 | `$0.000064` |
| Disruption Intelligence Agent | `gpt-6-luna` | low | `AERIS_OK` | 24 | 8 | 32 | 0.975 s | 1 | `$0.0000064` |
| Recovery Strategy Agent | `gpt-6.2-sol` | medium | `AERIS_OK` | 24 | 8 | 32 | 1.494 s | 1 | `$0.000128` |

Aggregate usage was 72 input tokens, 24 output tokens, and 96 total tokens
across three HTTP requests. The estimated total cost was `$0.0001984` using
the verified standard short-context rates. The Agents SDK did not expose a
returned model identifier in the result object, and reasoning tokens were not
reported separately.

## Safeguards and evidence boundary

- `MAX_MODEL_CALLS_PER_WORKFLOW=15` remains preserved.
- No application startup, health-check, polling, or scheduled model calls are
  present.
- No fallback models or automatic retries are permitted by the verification
  configuration.
- No database files exist yet; database files belong to the Phase 1 migration
  process.
- Figma verification and paid inference verification are complete and must not
  be repeated as part of routine regression validation.

Phase 1 requires separate authorization. Deferred work includes operational
agents, schemas and migrations, real workflow services, additional dashboard
screens, and consequential simulated actions.
