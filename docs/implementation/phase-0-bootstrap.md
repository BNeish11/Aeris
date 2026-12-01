# Phase 0 Bootstrap Record

## Scope

Phase 0 establishes the local development foundation only. It does not implement operational data, database migrations, monitoring, recovery logic, agents, compliance/scoring, dashboard tabs, approvals, or simulation.

## Verified

- Git 2.53.0.windows.2
- Python 3.12.10
- Node.js v24.15.0
- npm 11.12.1
- Authenticated `origin` access and `main` branch at commit `845ba8508c23e38c028f23bdd36c874141d8b0aa`
- SQLite availability through the Python interpreter
- FastAPI health response and local CORS behavior
- Frontend TypeScript and Vite production build
- Offline AI default in the backend configuration and UI shell
- Official OpenAI model catalog entries for the three proposed model IDs and their requested reasoning levels
- Official OpenAI Agents SDK installation and structured-output/orchestration documentation

## Bootstrap packages

Backend packages are pinned in `backend/requirements.txt`. Frontend dependencies and their lockfile are managed separately in `frontend/package.json` and `frontend/package-lock.json`.

## Open verification items

- Figma MCP authentication, nine-frame inspection, component/state inventory, and token mapping.
- Account entitlement and active API access for the three proposed model IDs.
- Any model substitutions or paid active connectivity test require explicit user approval.
- Figma MCP authentication and design access; the referenced Figma URL returned HTTP 403 through the available web access path.

## Evidence boundary

No live or test SQLite database exists yet. The Phase 0 health endpoint does not call OpenAI and does not report operational metrics. All AI configuration is placeholder/offline configuration until verified against official documentation and account access.