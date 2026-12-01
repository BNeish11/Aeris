# AERIS Phase 6 — Frontend Foundation

## Scope

Phase 6 establishes the React/TypeScript/Vite frontend shell, navigation,
design tokens, typed client boundary, UI state boundary, and local demo
authentication. It does not implement tab data workflows, SSE, approvals,
simulated execution, or Phase 7+ functionality.

## Implemented

- Added the approved frontend foundation dependencies: React Router, TanStack
  Query, Zustand, Lucide React, and React Flow.
- Replaced the bootstrap status shell with a persistent AERIS application
  shell:
  - 240px / 68px collapsible sidebar.
  - Sidebar-only navigation icons and teal active indicator.
  - Header breadcrumb, connection status, test-mode badge, timestamp context,
    and sign-out control.
  - Central scrolling content and command-center boundary.
- Added protected route shells for Overview, Operations, Disruptions,
  Recovery, Progress, Scenario Lab, Analytics, Activity & Audit, and Settings.
- Added Figma-aligned Overview foundation structure for status score, summary
  metrics, disruptions, updates, and workflow sections. Unavailable backend
  data is explicitly labeled rather than fabricated.
- Added accessible shared visual/state patterns for cards, empty states,
  status labels, focus rings, and foundation placeholders.
- Added `frontend/src/api/client.ts` and Zustand UI state in
  `frontend/src/store/useUiStore.ts`.
- Added browser-local COO demo authentication as the explicitly selected Phase
  6 boundary. This is not production identity integration and must not protect
  consequential mutations.

## Design reference

The authenticated Figma MCP file `QYTQaRKOssUEyqbEAADA76`, Overview node
`3:5`, was inspected read-only. The implementation uses the approved
`#0B1420` background, `#111F2D` sidebar, `#172838` cards, `#203444`
secondary surfaces, `#304451` borders, teal/green/yellow/red status colors,
Roboto fallback typography, tabular numerals, square edges, and no decorative
gradients or shadows. The Figma Overview is treated as visual reference only;
its placeholder metrics are not operational requirements.

## Validation

- Frontend lint: passed.
- Frontend production build: passed.
- Existing backend regression suite: 29 tests passed.
- `pip check`: passed before Phase 6 changes.
- No paid API calls or external data calls were made.

## Known limitations

- The nine routes are foundation shells; their operational API integrations
  are deferred to Phase 7.
- Demo auth is frontend-only by explicit Phase 6 decision, differing from the
  master prompt's preferred backend session validation. It must be replaced
  before production-like protected mutations.
- No frontend test runner was added in this phase; focused component tests
  remain part of the next frontend validation increment.
