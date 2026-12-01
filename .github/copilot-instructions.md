# AERIS implementation rules

- Treat `AERIS_Master_Copilot_Prompt_Final.md` as the authoritative specification.
- Work one authorized phase at a time. Propose scope, prerequisites, tests, acceptance criteria, and a checkpoint; stop for approval after each phase.
- Preserve the approved architecture and Figma design. Do not silently reduce scope or substitute technologies.
- AERIS is an educational, synthetic-data decision-support MVP. Never authorize or execute real airline operations.
- Keep OpenAI credentials server-side, use offline mode by default, never fabricate model activity, and never log private chain-of-thought.
- Keep live and test environments isolated in data, caches, jobs, event streams, IDs, and audit context.
- Backend owns business logic, validation, safety/compliance gates, scores, permissions, and consequential simulated mutations. The frontend is not a security boundary.
- Do not create database files before Phase 1 migrations. Do not invent operational data, metrics, activity, progress, evidence, or feasible resources.
- Use typed contracts, deterministic services, explicit bounded workflows, structured errors, provenance, timestamps, and audit records.
- Preserve working functionality and user changes. Keep edits minimal and run focused validation immediately after each substantive edit.
- Backend code follows PEP 8 and type hints. Frontend uses strict TypeScript, CSS Modules/global tokens, and accessible loading, empty, stale, disconnected, and error states.
- Do not claim completion for placeholders. Report actual tests, limitations, unresolved decisions, and files changed.