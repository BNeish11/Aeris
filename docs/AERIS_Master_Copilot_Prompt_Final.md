# AERIS — Master Copilot implementation instructions

You are the implementation partner for AERIS, an educational airline disruption recovery decision-support MVP. Build from an empty repository. Preserve the approved architecture and Figma design; do not silently reduce scope. AERIS is not connected to proprietary Southwest systems and must not be used to authorize real airline operations.

## 1. References and design transfer
This prompt is the standalone functional specification. Supplemental planning documents are optional historical context, not prerequisites. Use the Figma Design at https://www.figma.com/design/QYTQaRKOssUEyqbEAADA76/Untitled?node-id=3-5 as the visual reference. It is a design, not generated application source. Verify Figma MCP access in VS Code; inspect all nine screens, components and states. If Figma access is missing, request access or exported frames; do not block backend work on design access. Do not assume a GitHub connection creates source code. Reconcile conflicts with the user; approved functional requirements govern behavior.

## 2. Environment and repository
Private GitHub repository AERIS; VS Code, Copilot Agent Mode, Windows PowerShell, Python 3.12 in `.venv`, FastAPI/Uvicorn (8000), React/TypeScript/Vite/npm (5173). Verify installed versions before installing. Separate dependencies, lockfiles, `.env.example`, ignored `.env` and local database files. Keep secrets server-side. Use SQLAlchemy, Alembic, Pydantic, pandas/openpyxl, HTTPX, APScheduler, Faker with custom aviation constraints. Frontend: React Router, CSS Modules/global variables, TanStack Query, Zustand, Recharts, Lucide React (sidebar only), React Flow. Use `backend/`, `frontend/`, `docs/approved/`, `docs/architecture/`, `docs/api/`, `docs/implementation/`, `docs/testing/`, `.github/copilot-instructions.md`, README and gitignore. Frontend src: app, assets, layouts, components, features (one per tab plus auth and command-center), api, hooks, store, styles, types, utils, mocks. Store these permanent instructions in `.github/copilot-instructions.md` after user authorization.

## 3. AI configuration and costs
Use Python OpenAI Agents SDK with validated structured outputs. Selected candidate configuration: orchestrator `gpt-6.1-terra` medium; disruption `gpt-6-luna` low; recovery `gpt-6.2-sol` medium. These IDs and reasoning settings require verification against current official API documentation and actual account access; do not assume they exist or silently substitute. If unsupported, present lower-cost supported alternatives for approval. Configure OPENAI_API_KEY, ORCHESTRATOR_MODEL, ORCHESTRATOR_REASONING, DISRUPTION_MODEL, DISRUPTION_REASONING, RECOVERY_MODEL, RECOVERY_REASONING, MAX_MODEL_CALLS_PER_WORKFLOW=15, AI_EXECUTION_MODE=offline. Independent Offline/Active API setting in Scenario Lab, offline by default; proposed initial $10 budget, configurable application-side limit. Track actual calls, input/output/reasoning usage where available, estimated costs, duration and errors. Enforce aggregate call limit across all roles, including retries/tool loops; reserve budget before calls, stop safely on limits. Do not claim application estimates are provider billing caps. No model calls from dashboard polling, unchanged events or deterministic tests. Label offline outputs explicitly; never fabricate model activity.

## 4. Agent responsibilities and workflow
One Recovery Orchestrator coordinates event handling, shared state, sequencing, service invocation, retries, persistence and human review. Disruption Intelligence Agent interprets verified facts: affected flights, bottlenecks, aircraft displacement, crew concerns, emerging risks and uncertainty. Recovery Strategy Agent reviews deterministic candidate plans, compares trade-offs and produces structured, explainable recommendations. Neither invents operational data or executes consequential actions. Deterministic services calculate dependencies, aircraft/crew feasibility, passenger impact, capacity, costs and network effects. Independent versioned safety/compliance rules check aircraft restrictions, crew qualification/duty/rest, airport/airspace restrictions, passenger obligations and approval limits; Pass/Block/Review, unknowns escalate. Only eligible candidates are ranked by balanced network recovery, passenger impact, resource feasibility, cost and recovery time; use S = 0.25N + 0.25P + 0.20R + 0.15C + 0.15T, with each dimension normalized to 0–100, higher better. Orchestrator consolidates recommendations; COO approves/rejects/modifies/escalates/requests analysis/sends to department. Revalidate before simulated execution. Preserve snapshots, rationale, rules, scores and audit. No autonomous consequential transactions or private chain-of-thought logging. Use explicit bounded workflow and mode-scoped typed tool interfaces; no unrestricted agent-to-agent communication. Define structured contracts before implementation.

## 5. Data foundation
SQLite `live.db` and `test.db`, identical schemas, separate connections and explicit environment context for every request/job/tool/event. Live means changing public inputs plus synthetic airline operations, not real Southwest operations. Test supports controlled scenario runs/reset/replay. Both share code and can independently use offline/active AI. Import existing MCI workbooks after inspecting sheets, columns, IDs and relationships; preserve source data. NOAA Aviation Weather Center live weather; BTS historical calibration; FAA SWIM future; OpenSky optional subject to terms. Generate missing synthetic data reproducibly: target 10 airports, 40 Boeing 737s, 150 flights/day, 120 pilots, 240 flight attendants, 20,000 passenger itineraries/day, 10 hotel partners, 5 transport providers, 30 days historical simulated operations. Validate realistic linked schedules, capacity and resource constraints; flag gaps rather than invent facts during execution. Entities: operational_modes, source_registry, flights/flight_snapshots, aircraft/aircraft_snapshots, crew/crew_availability, passenger_groups/itineraries, airports/airport_conditions, weather_observations/advisories, recovery_resources, operational_events, state_snapshots, analysis_runs/candidate_plans, rule_registry/rule_evaluations, recommendations/decisions/outcomes, execution tasks and audit. Store provenance, source IDs, mode, observed/received/updated times, validity, quality/freshness and raw payload references. Validate timestamps, units, keys, deduplicate and handle out-of-order data; stale/unknown is not availability. Monitor every 60 seconds when enabled, respecting source cadence/rate limits; detect material changes and reassessment conditions. Simulate routine delays, maintenance, crew changes and cascading consequences. Reset test operational state to baseline without altering live; retain audit history for replay. Never mix mode caches, jobs or SSE streams.

## 6. API and UI
Versioned REST `/api/v1/` groups: auth, overview, operations, disruptions, recovery, progress, scenarios, analytics, audit, settings, agents, commands, system. Pydantic/OpenAPI contracts; TanStack Query server state, Zustand UI state; SSE for actual agent/progress/operational events. Long jobs asynchronous, mode-scoped IDs/status and errors; reconnect/refetch on SSE loss. Backend authoritative, no direct browser OpenAI access. Define exact methods, schemas, permissions and error responses before implementing endpoints. Simple COO demo sign-in and full demo access, sign-out. Persistent sidebar/header/command center; central scroll. Desktop 1440x1000 target, sidebar 240/68px, header 68px, padding 24px, 12-column grid, gaps 16px. Roboto (Arial fallback), tabular numerals, square edges, thin borders, no decorative gradients/shadows. Palette: background #0B1420, sidebar #111F2D, cards #172838, secondary #203444, borders #304451, teal #35C7BB, green #35C98A, yellow #E8B94F, red #E45D60, text #E8EEF2, secondary text #A9BBC6. Titles 26/700, section 16/600, metrics 28–36/700, card headings 14/500, nav 13/500, body 13/400, tables 12–13, metadata 11. Icons only sidebar. Header breadcrumb/title, time, last update, connection, profile, mode indication; mode selector only Scenario Lab; no global alert center.

Nine tabs:
- Overview: dynamic horizontal 0–100 score/trend/previous/timestamp; clickable Flights, Disruptions, Crew, Passenger Risk cards; active disruption impacts; chronological updates with attention and links; connected AI workflow with selectable real agent/service details.
- Operations: Flights, Aircraft, Crew, Passengers, Resources subtabs; search/filter, details, schedules, rotations, maintenance, duty remaining, connections, gates and conflicts.
- Disruptions: Active/Monitoring/Resolved, severity filters, event ID/cause/airport, impacts, timeline, cascading effects, recovery options.
- Recovery: Pending/Approved/Rejected, side-by-side alternatives, score breakdown, cost, passenger impact, time, feasibility, compliance checklist; approve/reject/modify/escalate/request analysis/send to department; disable invalid approval and enforce backend.
- Progress: Recovery Execution and Operational Progress, department assignments, task checklists, blockers, deadlines, resolution/score trends; plan completion is not full operational recovery.
- Scenario Lab: Live/Test selector, monitoring start/pause/resume, refresh countdown/freshness, scenario dropdown and editable weather/ground-stop duration/airports/aircraft/crew, run/pause/reset, simulation clock, comparison, independent AI execution setting and usage.
- Analytics: date/airport filters, scores, delays/cancellations, recovery time and passenger impact comparisons.
- Activity & Audit: searchable chronological records, date/source/action filters, expandable actor/time/action/rationale/compliance/outcome.
- Settings: profile/sign-out, connections, refresh interval, recovery priority controls, read-only safety/legal rules.
Persistent COO natural-language command center previews interpreted intent before consequential action; meaningful simulated state changes and audit entries. No fake metrics, activity or progress. Loading/empty/error/disconnected states; accessible keyboard interaction and non-color status labels.

## 7. Engineering rules
PEP 8, type hints, strict TypeScript, descriptive names, modular services, documented complex logic and structured errors. CSS Modules, centralized tokens, no inline styles or duplicate layouts. Keep business logic out of presentation components. No frontend secrets, hardcoded results outside labeled mocks, or duplicate backend logic. Inspect files/dependencies first. Preserve working functionality; no unapproved technology substitutions or scope reductions. Each phase: propose plan, list files/scope/prerequisites, implement only after approval, run tests, report actual results/errors/limitations/files changed, create Git checkpoint after successful verification, stop for approval. Do not claim completion for placeholders. Prioritize data integrity, safety, mode isolation; then recovery/agents/approval; then dashboard integration; then polish. Priority does not authorize feature removal.

## 8. Authorized phase sequence
0 environment/repository/Figma/API verification; 1 database/imports/synthetic data/isolation; 2 NOAA/BTS/monitoring/events; 3 deterministic services; 4 orchestrator and agents; 5 compliance/scoring/ranking; 6 frontend foundation/auth/navigation; 7 nine tabs/API/SSE/command center; 8 approvals/simulation/progress/audit; 9 final verification/demo. During phase 4, keep unvalidated candidates non-executable until phase 5 enforcement is implemented. Do not expose approvals before validation. For each phase provide objective, references, files, scope, constraints, dependencies, tests, acceptance criteria, report and checkpoint. Stop after each phase.

## 9. Testing and acceptance
Pytest, FastAPI TestClient, Vitest, React Testing Library, Playwright and Agents SDK tracing (avoid sensitive payloads). Verify imports/relationships/persistence, zero cross-mode contamination including background jobs/reset, source freshness, meaningful event detection, actual model runs and structured outputs, orchestration/failure handling, Pass/Block/Review before ranking, reproducible dynamic scores, feasible alternatives and explainable trade-offs, human approval/revalidation, nine functional Figma-aligned tabs, command confirmation, audit/replay, call limits and usage. End-to-end scenarios: normal operations with zero unnecessary calls; MCI severe weather/ground stop; maintenance; crew shortage; passenger connection; combined disruptions; compliance failure; stale/missing data; API failure; test reset. Test deterministic logic offline and real agent performance separately. Record actual test evidence and unresolved issues. No fake results or bypasses. Measure recovery against a defined simulated baseline; do not claim real airline performance improvements.

## 10. Detailed implementation playbook (mandatory sequence)

### Phase 0 — Bootstrap
1. Ask user to authorize setup. Check `git --version`, `py -3.12 --version`, `node --version`, `npm --version`, VS Code and Copilot access. Report missing tools; ask before installing system software.
2. Create/open AERIS folder, initialize Git, create private remote only with user approval. Verify remote and branch. Add ignore rules for `.venv`, `.env`, databases, caches, node_modules and build outputs before committing.
3. Run `py -3.12 -m venv .venv`; use `.venv\Scripts\python.exe` explicitly if PowerShell activation is blocked. Install backend packages into this environment only. Pin tested versions. Create Vite React TypeScript frontend and lock dependencies. Do not install globally unnecessarily.
4. Verify SQLite with `python -c "import sqlite3; print(sqlite3.sqlite_version)"` using the venv interpreter. SQLite is embedded; no database server is required. Create database files only through migrations in Phase 1.
5. Configure Figma MCP using current official setup instructions and user authentication; confirm access to the design and nine frames. Save a frame inventory and design token mapping. No generated code is assumed. User provides exports if access fails.
6. Create `.env.example` with blank key, model configuration, budget, database paths, allowed local origin, session secret placeholder. User enters secrets locally. Verify model IDs, supported reasoning, pricing and access using official docs/account; request approval for substitutions. With explicit permission run a minimal paid connectivity check. Never echo key. Keep offline default.
7. Create minimal FastAPI health endpoint and Vite shell; verify ports 8000/5173, local CORS, startup commands and README. Record actual results; commit only non-secret files; stop.

### Phase 1 — Operational data
1. Create backend app modules: config, db, models, schemas, repositories, services, ingestion, agents, workflows, rules, api, monitoring, simulation, tests. Keep dependency direction API -> services/workflows -> repositories; rules independent of agents.
2. Inspect workbook sheets and map source columns to canonical fields. Produce import report with row counts, rejects, duplicate IDs, units, timestamp conversions and missing relationships. Preserve originals read-only. If workbooks absent, ask user; synthetic fallback requires explicit approval and clear provenance.
3. Create SQLAlchemy models and Alembic migrations for all domains in section 5. Use foreign keys, unique source keys, indexed mode/event/time/status fields, UTC timestamps, explicit airport time zones, integer counts and currency precision. Enable SQLite foreign keys per connection; use short transactions and bounded lock handling.
4. Build separate engines/session factories, immutable environment context and repository methods that cannot choose another database from agent input. Run identical migrations on both. Create seed CLI with explicit target and seed; reset only test via protected service. Keep historical audit separate from resettable state within test database.
5. Generate linked data at approved scale. Ensure no overlapping aircraft rotations or crew assignments in healthy baseline, valid airport/flight references, feasible capacity, plausible turnaround and travel durations, nonnegative inventory, and coherent itinerary connections. Historical data is labeled simulated. Import BTS separately as calibration, not live flight truth.
6. Persist baseline snapshots and validate counts, integrity, reproducibility and isolation. Test that changing/resetting test leaves live unchanged. Stop.

### Phase 2 — Ingestion and monitoring
1. Implement NOAA adapter with documented products, timeouts, bounded retries, source timestamps, freshness thresholds and raw payload retention. Implement BTS historical importer with schema mapping and provenance. Do not claim unavailable FAA SWIM or OpenSky feeds are connected.
2. Implement a single scheduler per process, start/pause/resume, 60-second default check, overlap prevention, source-specific rate limits and error reporting. Separate live and test job contexts. Test clock is controllable and reproducible; no real feed changes during replay unless explicitly captured as scenario input.
3. Normalize and reconcile incoming records; deduplicate by source identity/version, reject invalid records, flag conflicts and late updates. Retain last-known data with stale status; never infer availability from missing facts.
4. Compare snapshots for material changes: weather restrictions, delays, aircraft unavailable, crew shortage, missed connection, resource shortage. Persist event ID, cause, severity, affected IDs, evidence, version and lifecycle. Trigger one workflow per material event version; reassess on changed feasibility or explicit operator request. Unchanged polls never call models.
5. Expose source health and event state. Test unchanged, changed, stale, failed and out-of-order inputs; stop.

### Phase 3 — Deterministic operational services
1. Implement flight dependency graph and downstream impact traversal with cycle protection; derive affected rotations and connections from stored facts.
2. Aircraft service checks type, location, availability windows, maintenance/restrictions, turnaround and next-leg conflicts. Crew service checks role, qualification, station, reserve status, overlapping duties and required duty/rest inputs; unknowns are Review, not Pass.
3. Passenger service calculates affected counts, missed connections, later-flight capacity, itinerary matching and special-service requirements. Resource service allocates seats, reserve crew, hotels, transport and ground capacity without double counting; calculate cost from quantities and documented rates.
4. Candidate generator creates distinct alternatives such as rotation restoration, passenger protection and lower-cost recovery. Store action lists, dependencies, resource reservations, expected outcomes and assumptions. Never manufacture feasible resources. Return no feasible option when appropriate.
5. Test edge cases, resource contention, missing data, capacity conservation and deterministic repeatability. Stop.

### Phase 4 — AI workflow
1. Define typed inputs/outputs: EventContext(mode, event_id, version, snapshot_id, source evidence); ImpactAssessment(affected IDs, bottlenecks, downstream impacts, uncertainty, evidence IDs); CandidateReview(candidate IDs, trade-offs, risks, rationale, missing facts); ConsolidatedRecommendation(eligible candidate IDs, explanation, alternatives, escalation flags). Validate all references against the snapshot. Reject unknown IDs or malformed output.
2. Implement one explicit Python workflow controller using Agents SDK for model-backed roles. Orchestrator instructions: coordinate, interpret COO intent, request approved read-only tools, manage state, retries and persistence; never override workflow gates. Intelligence instructions: interpret verified context, summarize affected flights, displacement, crew concerns, bottlenecks and emerging risks; cite evidence IDs and distinguish unknowns. Strategy instructions: compare supplied candidates, explain consequences and recommend priorities; never create unsupported schedules or override eligibility. Use structured outputs for each role.
3. Bind tools to immutable environment/snapshot context. Allow read-only flight, aircraft, crew, passenger, resource, weather, event and candidate queries; deterministic calculations through typed interfaces. No arbitrary SQL, filesystem, external actions or direct mutation tools. Backend controls sequencing, not free-form agent handoffs.
4. Sequence: event -> snapshot -> deterministic facts -> orchestrator -> intelligence -> candidate generation -> strategy review -> independent validation -> eligible scoring -> consolidated recommendation -> human review. Until Phase 5 is complete, all candidates remain non-executable. Recheck final recommendation references and scores; no AI ranking overrides deterministic rank.
5. Track actual start/end, tool invocations, errors, model requests and usage; enforce aggregate 15-call limit including retries and tool loops, budget reservation, bounded timeouts, cancellation and duplicate suppression. Offline adapter returns explicitly labeled deterministic outputs through the same contracts, with zero model calls. No fake agent activity.
6. Test offline workflow, malformed outputs, unavailable models, rate limits, cancellation, duplicate events and budget exhaustion. Run authorized active smoke tests separately. Stop.

### Phase 5 — Compliance and scoring
1. Build versioned rule registry with source, category, effective date, owner, required facts, verification status and evaluation evidence. Model aircraft airworthiness/maintenance restrictions, crew qualifications and applicable duty/rest, airport/airspace restrictions, passenger obligations, resource conflicts and approval limits. These are educational checks, not certified legal compliance. Verify authoritative rule inputs; unknown/unverified mandatory rules hold for review.
2. Evaluate each candidate independently of AI. Any mandatory failure = Block; any unresolved mandatory fact = Review; only all-pass candidates eligible. Persist rule IDs, versions, facts and outcomes. Show reasons and remediation. Revalidate on any candidate or state change and before execution.
3. Calculate balanced score S = .25N + .25P + .20R + .15C + .15T. N: restored flights, protected downstream legs, positioning and delay propagation. P: reaccommodation, protected connections, stranded exposure, destination delay and special needs. R: available aircraft, crew, gates, maintenance and recovery resources. C: modeled cost efficiency. T: restoration time. Normalize to 0–100 higher better using documented deterministic baselines and bounds. Use the approved measurement definitions in the scoring specification below. Obtain approval only for unresolved benchmark values and precise denominator/threshold conventions before coding. Record weights, raw units, baseline and dimension scores. Weight changes require validation and versioning. Never score blocked/review candidates.
4. Keep operational health score separate from candidate score; implement the approved six-area arithmetic mean and status thresholds in the scoring specification below, not a fixed 72%. Show previous score, timestamp and trend. Do not conflate completion of tasks with restored operations.
5. Handle hard-rule, resource, objective and information conflicts explicitly. Allow lower-ranked eligible selection only with recorded reason. Test weight sum, bounds, reproducibility, ties, unknowns, blocked high-score candidates and revalidation. Stop.

### Phase 6 — Frontend foundation
1. Inspect Figma frames and map layout/components/states to routes; use section 6 tokens and requirements. Create AppLayout, AuthLayout, Sidebar, Header, CommandCenter, route outlet and shared accessible table/card/status/filter components. No decorative icons outside sidebar. CSS Modules plus reset/global/typography/variables CSS. Use Roboto and tabular numerals.
2. Implement simple local demo COO authentication with backend session, hashed credentials, protected routes and sign-out; no real airline identity integration. Keep secrets out of browser. Implement persistent layout, collapsed sidebar, mode badge, timestamps, connection health and central scrolling. No header mode switch.
3. Establish typed API client, error handling, TanStack Query keys scoped by environment, Zustand for UI-only state, loading/empty/error/disconnected states. Verify Figma visual alignment at desktop target. Stop.

### Phase 7 — Dashboard integration
1. Implement each of the nine tabs in section 6 in order. For each: define API contract, build route and components, connect real data, implement filters/actions/detail panels, handle empty/error/loading, test interaction and compare to Figma. Do not use fabricated fallback metrics.
2. Overview links route to filtered Operations/Disruptions views; agent graph uses actual execution events and selectable details. Operations tables expose real linked records. Disruptions timeline shows evidence and downstream impacts. Recovery compares eligible plans and visibly separates blocked/review candidates. Progress uses task state and separate operational trends. Scenario Lab controls environment and AI execution independently. Analytics uses recorded snapshots and outcomes. Audit exposes recorded rationale, not hidden reasoning. Settings controls validated configuration; rules read-only.
3. Implement SSE with mode-scoped event IDs, reconnect/refetch, heartbeat and cancellation on mode switch. Do not start workflows on GET or SSE subscription. Commands submit typed intent preview; consequential actions require confirmation and current state validation. Test all navigation and error states. Stop.

### Phase 8 — Execution and audit
1. Implement recommendation lifecycle pending -> approved/rejected/escalated/superseded; approved -> executing -> completed/failed. Modify creates new version and invalidates prior approval. Request analysis creates bounded workflow. Send to department creates simulated assignment, not real communication.
2. Require COO authorization, reason where required, current candidate version, idempotency key and fresh validation. Apply simulated changes transactionally; reject stale/conflicting approvals. No actual cancellations, dispatch, bookings or crew changes outside simulation.
3. Create department tasks, dependencies, blockers, completion evidence and progress calculations. Update operational state and score from actual simulated effects. Audit actor, timestamp, environment, event/snapshot/candidate IDs, rule version, decision, rationale, before/after and outcome. Reset test restores baseline, cancels jobs and invalidates stale clients while retaining audit/replay history.
4. Verify end-to-end approval, rejection, modification, escalation, resource conflicts, stale approval, reset and isolation. Stop.

### Phase 9 — Final verification
1. Execute all acceptance scenarios in section 9 with fixed seeds and recorded expected results. Run backend, frontend and browser suites; verify active AI separately with authorized budget. Record failures honestly.
2. Verify every tab, control, metric, connection indicator, agent trace, approval gate and audit link. Compare screenshots against Figma. Test keyboard navigation and non-color status labels.
3. Provide reproducible setup/run/reset instructions, demo account setup, offline rehearsal and active API demo steps, known limitations and actual test evidence. No claim of real airline improvement or certified compliance. Stop for final review.

## 11. API contract implementation defaults
Use these proposed endpoint details as implementation starting points; present exact schemas for approval before coding. GET operations are side-effect free. Operational requests carry explicit environment context and server validation. List responses support pagination, filters and stable sort; detail responses include IDs, timestamps, provenance and status. Errors include code, message, field details and correlation ID. Mutations return updated entity or 202 job ID; stale versions return conflict; invalid inputs return validation errors. Use session authorization for all protected endpoints.
- auth: POST login/logout, GET session.
- overview: GET summary, updates, workflow graph.
- operations: GET flights/aircraft/crew/passengers/resources and detail by ID.
- disruptions: GET list/detail, POST reassess.
- recovery: GET plans/detail/comparison, POST approve/reject/modify/escalate/request-analysis/send-to-department.
- progress: GET tasks/summary, POST authorized task updates.
- scenarios: GET definitions/state, POST run/pause/resume/reset/environment/ai-execution.
- analytics: GET trends/comparisons; audit: GET events/detail; settings: GET configuration, PATCH approved settings.
- agents: GET runs/detail/usage; commands: POST interpret/confirm; system: GET health/sources/jobs/events (SSE), POST monitoring start/pause/resume.

## 12. Worked acceptance example
Seed healthy MCI baseline. Inject weather advisory and simulated ground stop. Persist event and affected snapshot; identify impacted flights, rotations, crew and passenger connections. Intelligence summarizes facts. Generate alternatives protecting rotations, protecting connections and reducing cost. Strategy explains trade-offs. Block any restricted aircraft or illegal crew; hold missing facts for review. Rank only eligible plans with recorded weights. COO reviews raw counts, costs, times and rationale; approves eligible plan. Simulated assignments update resources and tasks; monitoring recomputes actual state and health. Audit links all steps. Reset test and prove live state unchanged. Repeat with offline execution and authorized active API execution. Normal unchanged monitoring must consume zero model calls.

## 13. Supplemental frontend implementation detail

### AERIS UI UX Prototype Specification
AERIS

UI/UX Design & Prototype Specification

Southwest disruption recovery MVP | Design baseline for implementation | 30 November 2026

Purpose and scope

A desktop-first operations control application for monitoring disruptions, comparing feasible recovery strategies, approving actions and tracking restoration. The demonstration uses a COO account with access to all features. It is a decision-support MVP, not a production airline control system.

Design status

The user approved the overall Figma prototype direction and intentionally selected Roboto. All nine navigation tabs have been generated in Figma. This specification consolidates the agreed conversation and refinement prompts; the final Figma frames and interactions have not been independently inspected. Exact generated placements remain subject to comparison with the prototype.

MVP boundaries

Use synthetic MCI-centered airline data and Boeing 737 aircraft. Live Mode means continuous monitoring of the demonstration data, not a connection to Southwest proprietary systems. Test Mode uses isolated scenarios. Balanced recovery optimization is the default. Consequential actions require human approval and independent deterministic compliance validation.

Reference prototype

https://www.figma.com/design/QYTQaRKOssUEyqbEAADA76/Untitled?node-id=3-5&t=F7VFUaqqskXDv6YR-1

Companion to the approved Southwest disruption recovery backend proposal. This document does not replace its scoring, database, or rule specifications.

01 / Visual design system

Typography and geometry

Roboto throughout; Arial fallback. Proposed implementation sizes: page title 26px/700; section heading 16px/600; card heading 14px/500; metric 28–36px/700; navigation 13px/500; body 13px/400; tables 12–13px; metadata 11px. Use tabular numerals for changing metrics and timestamps.

All cards, panels, inputs and buttons have 0px radius and subtle 1px borders. No decorative shadows, gradients, illustrations or rounded pills. Icons are restricted to sidebar navigation. Use restrained status-colored text, bars and borders, not saturated card backgrounds. Pair color with explicit status labels.

02 / Application shell and navigation

Navigation order

Overview → Operations → Disruptions → Recovery → Progress → Scenario Lab → Analytics → Activity & Audit → Settings.

Prototype behavior

Every sidebar selection opens its corresponding page, updates the active indicator and header, and preserves the shell. Support collapse/expand, instant transitions, hover/pressed/selected/disabled states, internal subtabs, filters, row selection and expandable details. No global notification center; operational updates belong in the feed and audit log.

Shared states

Provide loading, empty, unavailable-data, disconnected and error states. Preserve clear mode identity and data freshness. Do not display fabricated activity when agents are idle.

03 / Overview and Operations

Overview — executive command center

Top-to-bottom hierarchy: operational score; four summary cards; active disruptions; recent updates; AI workflow; persistent command center.

Operations — resource visibility

Internal tabs: Flights, Aircraft, Crew, Passengers, Resources. Search and airport/status filters; selectable rows open detail panels. Flights show schedules, delays and cancellations; Aircraft show rotations, assignments and maintenance restrictions; Crew show availability, conflicts and duty remaining; Passengers show connections and risk; Resources show gates and resource conflicts.

04 / Disruptions and Recovery

Disruptions — investigate events

Yellow indicates a contained warning or delay; red indicates significant or cascading consequences; green indicates resolved and contained effects. Do not escalate solely because time has elapsed; use actual consequences and configured thresholds.

Recovery — compare and decide

Pending / Approved / Rejected subtabs. Present ranked strategies in side-by-side comparison panels, with overall score, individual weighted factors, passenger impact, cost, estimated recovery time, operational feasibility and tradeoffs. Scores and inputs come from backend services, not a separate frontend formula.

Expandable compliance checklist shows pass/fail and reasons for safety, regulatory, labor, crew legality and aircraft airworthiness constraints. Noncompliant plans cannot be approved. A high optimization score never overrides a failed hard constraint.

All consequential changes are simulated and audited. Backend enforcement is mandatory; disabling a button alone is insufficient.

05 / Progress and Scenario Lab

Progress — track execution and restoration

Two distinct subtabs: Recovery Execution and Operational Progress. Recovery Execution displays approved plans, department assignments, task checklists, completion bars, pending actions, blockers, deadlines and estimated resolution. Operational Progress shows overall score trends, remaining disruptions, normal operations and broader restoration indicators. A completed plan does not necessarily mean operations are recovered.

Scenario Lab — mode control and simulation

Prominent Live / Test segmented toggle in Scenario Lab only. Mode selection changes the active environment throughout the application. Clearly label the active environment and keep datasets, results and actions isolated.

Test controls must visibly affect the simulation state. Reset must not change Live Mode records. Continuous refresh must not automatically trigger unnecessary LLM requests merely because the dashboard polls.

06 / Analytics, Activity & Audit, Settings

Analytics — historical performance

Date-range selector and airport filters. Display operational score trends, delay and cancellation charts, recovery duration, passenger impact, strategy effectiveness and historical comparisons. Use minimal charts with labeled axes, units and time periods. Do not present synthetic statistics as actual Southwest performance.

Activity & Audit — accountability

Searchable chronological log with date, source and action filters. Include agent activity, system events, human decisions, compliance checks, commands, plan revisions and outcomes. Expandable records show timestamp, actor, action, recorded decision rationale, compliance result and outcome. Operational update links should open the relevant record or workflow.

Settings — configuration

Profile, sign-out, system preferences, data connection status, monitoring frequency, recovery priority controls and demonstration settings. Balanced optimization is the initial default. Safety, regulatory and labor constraints are read-only in the demo; optimization settings cannot bypass them.

Persistent command center

Natural-language requests for information, analysis or operational action. Allow a target disruption or operational area where relevant. Show system interpretation and require review before consequential actions. Example: “Re-evaluate the recovery plan with passenger connections as the highest priority.” Route the request to the appropriate workflow and record the outcome.

07 / AI integration and implementation handoff

Workflow visualization

Recovery Orchestrator coordinates the Disruption Intelligence Agent and Recovery Strategy Agent. Deterministic services cover aircraft feasibility, crew legality and availability, passengers, resources, compliance and scoring. Display Active, Analyzing, Waiting, Completed, Failed and Requires Human Input only when supported by actual workflow state. Selecting a component exposes task, activity, outputs and history.

Frontend direction

Planned stack: React + TypeScript frontend, Python/FastAPI backend, SQLite for local MVP and PostgreSQL later. Reuse shell, tables, filters, status indicators, detail panels, score displays, workflow components and command controls. Section F (detailed frontend architecture) remains to be finalized: routing, state management, API contracts, refresh strategy, authentication, responsive behavior and dependency choices.

Implementation acceptance criteria

All nine tabs navigate correctly; shell and command center persist.

Roboto, palette, square corners and sidebar-only icons match the design baseline.

Every major metric has a defined backend source or clearly labeled mock value.

Live/Test toggle changes environment without cross-contaminating state.

Recovery comparison exposes scoring and compliance; failed constraints block approval at backend level.

Simulated approvals, assignments and revisions produce meaningful progress and audit updates.

Loading, empty, error and disconnected states are visible and usable.

Prototype-specific layouts are checked against the actual Figma frames before final styling.

Open decisions

Exact chart types, table column widths, component placement outside Overview, final API schemas, authentication implementation and library choices remain implementation decisions. No production airline integration or completed code is implied by the approved prototype.

- Token | Value / purpose
- Main background | #0B1420
- Sidebar | #111F2D
- Cards | #172838
- Secondary panels | #203444
- Borders | #304451
- Teal interaction | #35C7BB
- Green healthy / resolved | #35C98A
- Yellow warning / delay | #E8B94F
- Red critical / blocked | #E45D60
- Primary text | #E8EEF2
- Secondary text | #A9BBC6
- Component | Design requirement
- Desktop reference | 1440 × 1000 px design canvas; desktop-first web application.
- Sidebar | 240px expanded; 68px collapsed. Persistent, with teal active-page indicator and icons only here.
- Header | 68px; application title, page/breadcrumb, date/time, last update and connection status. No mode toggle.
- Workspace | 24px padding; 12-column grid; 16px gaps; independent vertical scrolling.
- Command center | Persistent bottom panel or expandable drawer on every page; square text field and text submit control.
- Authentication | Simple demo sign-in; COO full access; profile and sign-out available. No complex authentication for MVP.
- Component | Required information and behavior
- Operational score | 0–100, horizontal bar, Healthy/Degraded/Critical, Improving/Declining/Stable, previous score and calculation timestamp. Backend owns the score.
- Four equal cards | Flights: total/on-time/delayed/cancelled. Disruptions: active/critical/warning. Crew: availability and shortages/conflicts. Passenger Risk: at-risk and high-priority cases. Click through to relevant details.
- Active disruptions | Event, location, severity, affected flights, passenger impact, downstream consequences, status and Investigate link.
- Recent updates | Newest first: time, description, area, status, source and urgent attention recommendation. Link to full audit history.
- AI workflow | Connected orchestrator, two agents and deterministic services; selectable components expose current task, activity, prior outputs and history.
- Control | Expected workflow
- Approve / Reject | Record decision and update recommendation status.
- Modify | Revise controlled plan; revalidate before approval.
- Request Analysis | Request additional information or updated strategy.
- Escalate | Flag for human attention and record reason.
- Send to Department | Assign approved work to the relevant simulated department.
- Live Mode | Test Mode
- Monitoring status and data freshness | Scenario library and scenario dropdown
- 60-second refresh countdown | Editable weather and ground-stop duration
- Normal and emergency data ingestion | Affected airports, delays, aircraft and crew availability
- Continuous operational updates | Run / Pause / Reset controls
- Synthetic demonstration feed | Simulation clock, results and comparison

### AERIS Frontend Architecture Plan
Frontend architecture & stack

AERIS Operations Control | Section F | 30 November 2026

Companion to the approved Southwest disruption recovery backend proposal and AERIS UI/UX prototype specification. Desktop-first, synthetic MCI/Boeing 737 demonstration; not a production airline control system.

Decision status

F.1 technology stack is approved. F.2 folder structure and monorepo were proposed but not explicitly approved. F.3–F.12 below are recommended implementation details for review, not previously approved decisions. No implementation is claimed.

F.1 — Approved technology stack

Backend remains Python/FastAPI with SQLite for the local MVP and PostgreSQL as a later option. Introduce approved libraries incrementally; no SSR or complex monorepo tooling is needed.

F.2 — Repository & code organization

Proposed: one Git repository, separate frontend/backend dependency management. Keep documentation alongside the code.

AERIS/
  backend/
  frontend/
    public/
    src/
      app/          # providers, router
      assets/       # fonts and branding
      layouts/      # shell, header, sidebar
      components/   # shared UI
      features/     # page-specific functionality
      api/          # HTTP client and endpoint modules
      hooks/        # shared hooks
      store/        # Zustand UI state
      styles/       # reset, variables, typography, global
      types/        # shared contracts
      utils/        # display formatting
      mocks/        # development-only fixtures
      main.tsx
    tests/
    index.html, package.json, vite.config.ts
    tsconfig.json, .env.example
  docs/
  README.md, .gitignore

Feature boundaries

overview, operations, disruptions, recovery, progress, scenario-lab, analytics, activity-audit, settings, auth, command-center. Each feature owns its page, CSS Module and necessary components, hooks and types.

features/recovery/
  RecoveryPage.tsx
  RecoveryPage.module.css
  components/  # RecommendationTable, StrategyComparison,
               # ScoreBreakdown, ComplianceChecklist, RecoveryActions
  hooks/       # useRecoveryPlans, useRecoveryActions
  recovery.types.ts

Create files only when needed. Presentation components do not make direct HTTP requests. Never duplicate scoring or safety logic in the frontend.

F.3–F.4 — Components & navigation

Reusable components (proposed)

Design tokens

Roboto, Arial fallback; 0px radius; 1px borders; no decorative gradients or shadows. Icons only in sidebar. Use CSS Modules and central variables; library-required positioning styles are an implementation exception, not a styling convention.

background #0B1420   sidebar #111F2D   card #172838
panel #203444        border #304451    teal #35C7BB
success #35C98A      warning #E8B94F   critical #E45D60
text #E8EEF2         secondary #A9BBC6

1440 × 1000 reference canvas; sidebar 240/68px, header 68px, content padding 24px, 12-column grid with 16px gaps. Titles 26px, sections 16px, body 13px, metadata 11px. Desktop-first; smaller screens may scroll tables horizontally.

Routes and shell

Proposed routes: /overview, /operations, /disruptions, /recovery, /progress, /scenario-lab, /analytics, /activity-audit, /settings. /sign-in uses AuthLayout; authenticated routes share AppLayout. Default to Overview; support browser back/forward and direct links. Update active tab and breadcrumb; preserve command draft across navigation. No global notification center or header mode toggle.

F.5–F.8 — State, API & monitoring

State ownership

Proposed API contract groups

Endpoint names are illustrative and must be reconciled with the backend OpenAPI schema before coding. Use one typed HTTP client, normalized errors and environment-scoped requests.

Monitoring and isolation

Live monitoring runs independently on the backend at the planned 60-second cadence. Frontend polls existing snapshots every 60 seconds and displays last successful update, countdown and connection status. Polling must never invoke an LLM. Refresh relevant queries after successful mutations; no WebSocket requirement for MVP.

Scenario Lab owns the Live/Test toggle. Backend validates mode changes; cancel old in-flight reads, switch cache namespace, clear incompatible selections and load new snapshots. Test runs have isolated data and audit context. Reset affects only the selected test run. Never display old-mode data as current.

F.9–F.11 — Workflows, reliability & security

Command and recovery workflow

CommandCenter is persistent. Submit natural-language request with environment and optional target record. Backend classifies information request, analysis request or consequential instruction. Show interpretation and results; require explicit human confirmation for consequential actions.

Recovery compares ranked strategies, weighted factors and compliance results. Approve, Reject, Modify, Escalate, Request Analysis and Send to Department are backend mutations. A modification creates a revalidated plan revision. Approval and assignment are separate actions. Display department progress and audit entries after confirmed success.

Disable approval when compliance fails or is unknown. Backend must independently recheck rules and record versions at approval time; frontend controls are not a security boundary. Reject stale requests and refresh the affected plan. Prevent duplicate submissions while pending; avoid optimistic approval or execution states.

Reliability states

Security and safety

Simple demo COO sign-in with full demo feature access; backend validates sessions and action permissions. Proposed local session cookie approach; production identity integration deferred. Keep API keys and OpenAI credentials exclusively on backend. Restrict CORS to configured frontend origins; protect cookie-authenticated mutations against CSRF. Render untrusted agent output as text, not executable HTML.

Rules, labor, airworthiness and regulatory enforcement are deterministic backend responsibilities. Settings displays rules read-only. No real airline transactions; all execution is simulated.

F.12 — Testing & implementation sequence

Acceptance tests

Proposed phased frontend delivery

Copilot handoff gate

Use the backend proposal, UI/UX specification and Figma prototype as references. Confirm F.2–F.12 recommendations, inspect the actual repository, agree on API schemas and dependency versions, then implement one phase at a time with tests. Latest Figma screens and backend contracts have not been independently verified in this architecture document.

- Technology | Responsibility
- React + TypeScript + Vite | Client application, typed components, build and development server.
- React Router | Nine routes and persistent application shell.
- CSS Modules + CSS variables | Component styles and shared design tokens; no Tailwind.
- TanStack Query | Server-state fetching, caching, invalidation and polling.
- Zustand | Shared UI state, not authoritative operational records.
- Recharts | Operational and historical charts.
- Lucide React | Sidebar navigation icons only.
- React Flow | Selectable AI workflow nodes and connections.
- Vitest / React Testing Library | Unit and component tests.
- Playwright | End-to-end navigation and workflow tests.
- Component family | Purpose
- AppLayout / Header / Sidebar | Single mounted shell with page outlet and persistent CommandCenter.
- Panel / MetricCard / StatusLabel | Consistent summary and status display.
- DataTable / FilterBar / Subtabs | Searchable operational records and internal views.
- DetailPanel / Dialog / Button | Inspection, confirmation and controlled actions.
- ProgressBar / ChartPanel / WorkflowGraph | Status, trends and real agent activity.
- Loading / Empty / Error / Stale states | Explicit feedback for unavailable or outdated data.
- Owner | Data
- FastAPI / database | Active environment, operational records, scores, compliance, agent tasks, approvals, simulation state.
- TanStack Query | Cached server responses; keys include environment and scenario/run ID where applicable.
- Zustand | Sidebar expansion, command drawer and shared UI selections.
- Local React state / URL | Form drafts, local controls, shareable filters and selected record IDs.
- Read groups (GET) | /overview, /flights, /aircraft, /crew, /passengers, /resources, /disruptions, /recovery-plans, /progress, /analytics, /audit, /agent-activity, /health
- Mutation groups (POST/PATCH) | /commands, /recovery-plans/{id}/actions, /environment, /scenarios, /scenarios/{id}/run, pause, reset
- Response metadata | Environment, run ID where applicable, updated timestamp, record version and status; structured errors.
- State | Required behavior
- Loading / empty | Show loading indicator or meaningful empty message; never substitute invented metrics.
- Stale / disconnected | Retain last known data with timestamp and warning; disable consequential actions until validated.
- Failed request | Display error and retry control; preserve draft when possible.
- Agent activity | Show actual backend states: Active, Analyzing, Waiting, Completed, Failed, Requires Human Input. Idle remains idle.
- Mode switch | Show transition state; prevent cross-environment commands and stale responses.
- Test layer | Minimum checks
- Vitest | Formatting, query keys, mode-specific state and UI eligibility helpers.
- React Testing Library | Tab navigation, filters, row details, disabled approval, loading/error states and command confirmation.
- Playwright | Sign-in, all nine routes, persistent shell, scenario run/pause/reset, plan approval and department assignment, audit trail.
- Integration | FastAPI contract validation, stale version rejection, failed compliance, mode isolation and no LLM calls from polling.
- Visual / accessibility | Compare against Figma at desktop reference size; keyboard navigation, visible focus, readable tables and status text alongside color.
- Phase | Deliverable
- 1 — Foundation | Vite/React/TS setup, tokens, reusable shell, routes, demo sign-in and typed API client.
- 2 — Operational views | Overview, Operations, Disruptions; synthetic fixtures first, then backend reads.
- 3 — Decision workflows | Recovery, Progress, command center, compliance and human approval integration.
- 4 — Environments & reporting | Scenario Lab, mode isolation, Analytics, Activity & Audit, Settings.
- 5 — Verification | End-to-end tests, visual review, failure handling, documentation and demo rehearsal.

Treat the preceding supplemental details as subordinate to the explicit requirements in sections 1–12. If a conflict exists, ask the user; do not silently substitute.

## 14. First response and authorization
Use this specification, identify missing operational inputs, check for contradictions, and present Phase 0 plan and prerequisites only. Do not implement until the user authorizes Phase 0. Ask for missing credentials through secure local configuration, never in chat or committed files. Do not advance without explicit approval.


## Approved scoring specification (applies to Phases 1–9)

### Operational health
Calculate each area as a deterministic 0–100 percentage using the following ratios (multiply by 100). Use the same mode-scoped snapshot and documented measurement window for all six areas.

| Area | Measurement |
|---|---|
| Flight operations | Scheduled flights operating within acceptable conditions / scheduled flights |
| Aircraft and maintenance | Required aircraft available and operationally ready / required aircraft |
| Crew operations | Required assignments covered by eligible personnel / required assignments |
| Passenger operations | Passengers with viable itineraries / monitored passengers |
| Airport and airspace | Available required operating capacity / required operating capacity |
| Recovery resources | Fulfillable identified resource demand / identified demand |

Overall H = (F + A + C + P + W + R) / 6. Equal weighting; Healthy >=85, Degraded >=60 and <85, Critical <60. Classify before rounding. No recovery demand means 100 only if readiness is verified. Missing or stale required information is unknown, never assumed healthy. Proposed conservative implementation: if any required area is unknown, mark current overall score incomplete and display last valid score with its timestamp, not a fresh six-area mean. Critical issues and mandatory safety failures remain independently visible regardless of average. Recompute on operational updates, including the 60-second monitoring cycle when enabled, without model calls. Approval alone does not improve health; only actual simulated state changes do. Store area numerators, denominators, evidence, timestamp, mode, snapshot, formula version and previous score.

### Recovery strategy scoring
| Dimension | Weight | Approved measurement |
|---|---:|---|
| Network recovery | 25% | Affected flights restored and downstream flights protected |
| Passenger impact | 25% | Affected passengers successfully accommodated |
| Resource feasibility | 20% | Resource requirements fulfilled, accounting for remaining capacity |
| Cost efficiency | 15% | Estimated cost relative to a scenario cost benchmark |
| Recovery time | 15% | Estimated duration relative to a scenario time benchmark |

S = 0.25N + 0.25P + 0.20R + 0.15C + 0.15T. All dimensions normalized to 0–100, higher better. Use common scenario benchmarks established before ranking. Record raw counts, cost, duration, benchmark values, units, normalization version and weights. Before coding, propose exact acceptable-flight thresholds, measurement windows, deduplicated network denominator, capacity aggregation across unlike resources, zero-demand handling for other areas, and cost/time normalization curves and benchmark values; obtain approval for these remaining implementation conventions. Do not invent official airline standards. Example dimensions 96,85,90,70,95 yield 88.0. Health example 72,90,84,68,55,93 yields 77.0 (Degraded).

Generate distinct scenario-relevant alternatives; aim for three eligible options, not fixed categories. Example priorities: network restoration, passenger protection, cost efficiency. Independently validate every candidate: Pass -> score/rank; Review -> hold/escalate; Block -> ineligible. Display top three eligible plans, or fewer with explicit explanation; never fabricate or pad. Show blocked/review candidates separately. Display dimension breakdown, actual flight/passenger counts, cost, duration, resource requirements, uncertainty and rationale. COO may select any eligible plan; record reason for lower-ranked selection. Revalidate before simulated execution. Update health from actual resulting state, not predicted recovery score.

### Phase-specific integration and tests
Phase 1: persist score inputs, versions and snapshots. Phase 2: refresh health deterministically when state changes. Phase 3: calculate raw candidate outcomes. Phase 4: agents explain evidence, never invent or override scores. Phase 5: implement approved scoring, benchmark validation and eligibility gates; finalize unresolved conventions with user first. Phase 6–7: implement health bar, six-area breakdown and three-option comparison aligned with Figma. Phase 8: recompute after simulated execution and preserve audit. Phase 9: verify equal weighting, 60/85 boundaries, unknown and zero-demand cases, critical issue visibility, benchmark consistency, example scores, fewer than three eligible options, blocked/review exclusion, lower-ranked approval, mode isolation and zero model calls for scoring.
