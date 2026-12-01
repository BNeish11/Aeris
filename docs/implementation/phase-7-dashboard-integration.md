# AERIS Phase 7 - Dashboard Integration

## Scope

Phase 7 connects the Phase 6 frontend shell to persisted Phase 1-5 data and
telemetry. It does not implement Phase 8 approvals, simulated execution,
department assignment, or operational state mutation.

## Implemented

- Added backend demo COO session endpoints:
  - `POST /api/v1/auth/login`
  - `POST /api/v1/auth/logout`
  - `GET /api/v1/auth/session`
- Added protected dashboard transport under `/api/v1/` for overview,
  operations, disruptions, recovery, progress, analytics, audit, agents,
  settings, environment transitions, command previews, and system events.
- Added strict `live`/`test` database selection at the API boundary. Reads
  return explicit `503 operational_data_unavailable` when a mode database has
  not been provisioned; they do not create an empty operational database.
- Added mode-scoped SSE output for persisted operational events with event
  IDs, reconnect filtering, heartbeat, disconnect checks, and cleanup.
- Added typed frontend dashboard client methods and environment-scoped query
  keys. Overview polling is 60 seconds and only reads persisted records.
- Replaced all nine Phase 6 foundation route placeholders with query-backed
  views for Overview, Operations, Disruptions, Recovery, Progress, Scenario
  Lab, Analytics, Activity & Audit, and Settings.
- Added record detail disclosure, filters/search for operational records,
  explicit empty/error/loading states, backend session sign-in, independent
  Live/Test and Offline/Active UI controls, and command intent previews.
- Added deterministic synthetic scenario records to both seeded environments
  and rendered them in Scenario Lab. Local Live mode remains isolated from
  Test mode and does not provide a Test reset control.
- Added Vitest/jsdom regression tooling and focused API-boundary tests.

## Safety and phase boundaries

- Offline remains the default AI mode. Dashboard polling, GET requests, and
  SSE subscription do not start workflows or invoke models.
- Command and recovery controls expose preview/eligibility boundaries only.
  Consequential approval, execution, assignment, and lifecycle mutations
  remain deferred to Phase 8.
- No fabricated operational metrics, agent activity, workflow progress, or
  fallback records are rendered.
- AI output remains text data; hidden chain-of-thought is not exposed.
- No paid API calls or external source calls were made.

## Changed files

- `backend/app/api/auth.py`
- `backend/app/api/contracts.py`
- `backend/app/api/dashboard.py`
- `backend/app/config.py`
- `backend/app/main.py`
- `backend/tests/test_phase7_dashboard.py`
- `frontend/src/api/dashboard.ts`
- `frontend/src/store/useUiStore.ts`
- `frontend/src/AppPhase7.tsx`
- `frontend/src/App.css`
- `frontend/src/main.tsx`
- `frontend/src/test-setup.ts`
- `frontend/src/api/dashboard.test.ts`
- `frontend/package.json`
- `frontend/package-lock.json`
- `frontend/vitest.config.ts`

## Validation

- Backend regression and Phase 7 API tests: 32 passed.
- Frontend Vitest tests: 2 passed.
- Frontend production build: passed.
- Frontend lint: passed.
- API checks covered authenticated session flow, anonymous rejection, mode
  isolation, unseeded-data handling, command preview non-executability, and
  SSE heartbeat.
- No OpenAI calls, paid API calls, or external network calls were made.

## Remaining limitations and deviations

- The existing repository has no production identity system; the backend
  session is intentionally a local demo COO session with an in-memory token
  store.
- SSE currently emits persisted events available at subscription time and a
  heartbeat. It does not supervise or start the explicit monitoring scheduler.
- Monitoring lifecycle controls, recovery lifecycle mutations, and task
  creation remain bounded by the Phase 8 services; Scenario Lab exposes the
  seeded synthetic scenario records and environment selection.
- The current frontend retains the Phase 6 global CSS surface while adding
  Phase 7 feature behavior; a later visual cleanup can split feature styles
  into CSS Modules without changing contracts.
- Figma independently exposed the Overview frame. The remaining tab layouts
  follow the approved architecture, navigation, and design tokens rather than
  inferred placeholder content from unavailable frames.
- Playwright visual/browser validation was not run because no Playwright setup
  exists in the repository; build, lint, Vitest, API, and backend regression
  checks were run.
