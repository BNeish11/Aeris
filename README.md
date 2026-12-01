# AERIS

AERIS is an educational airline disruption recovery decision-support MVP. It uses synthetic demonstration data and must not authorize real airline operations.

## Phase 1 status

Phase 0 currently provides:

- A pinned Python 3.12 backend environment in `.venv`.
- A minimal FastAPI health endpoint at `http://localhost:8001/api/v1/system/health`.
- A Vite React/TypeScript shell at `http://localhost:5173`.
- Offline AI configuration defaults and a non-secret environment template.
- Phase 1 data foundation with isolated Live/Test SQLite engines, canonical
  models, Alembic entry points, workbook staging, and deterministic seed
  utilities.

Phase 0 verification is complete. The shell still performs no automatic OpenAI
calls, and all AI execution remains offline by default. The verified design and
connectivity evidence is recorded in
[`docs/implementation/phase-0-bootstrap.md`](docs/implementation/phase-0-bootstrap.md).

## Local setup

### Backend

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
Copy-Item .env.example .env
.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --port 8001
```

Enter `OPENAI_API_KEY` only in the local, ignored `.env` file when an explicitly
approved connectivity test is required. Never commit or print the value.
Operational application startup, health checks, polling, and scheduled
monitoring must not make model calls.

Active AI runs require `AI_EXECUTION_MODE=active`, a server-side
`OPENAI_API_KEY`, and an explicit approval in the Overview "Live AI activity"
panel (or `approve_model_calls: true` on `POST /api/v1/ai/workflows/active`).
Each run is capped at 15 model calls with zero automatic retries. The panel
streams step metadata from `GET /api/v1/ai/activity`; it never shows model
reasoning.

### Frontend

```powershell
Set-Location frontend
npm install
npm run dev -- --port 5173
```

The Vite dev server proxies `/api` to `http://127.0.0.1:8001`, so the backend must run on port 8001. Set `VITE_API_BASE_URL` in `frontend/.env` only when using another local backend address.

## Verification

```powershell
.venv\Scripts\python.exe -m pip check
.venv\Scripts\python.exe -m unittest discover -s backend\tests -p "test_*.py"
.venv\Scripts\python.exe -c "import sqlite3; print(sqlite3.sqlite_version)"
.venv\Scripts\python.exe -c "from fastapi.testclient import TestClient; from backend.app.main import app; response = TestClient(app).get('/api/v1/system/health'); print(response.status_code, response.json())"
Set-Location frontend
npm run lint
npm run build
npm test
npm run test:e2e
```

The browser suite uses deterministic API fixtures for UI validation and runs
with the local Chromium installed by `npx playwright install chromium`. It does
not invoke active AI or external operational sources. Enter the local `coo`
demo user; no password is required. The session cookie is only a temporary
local access gate. Use Test mode and the Scenario Lab reset for offline
rehearsal. Active model validation requires a separately approved scope and
cost estimate and is not part of the default checks.

Verified Phase 0 backend pins are FastAPI `0.115.12`, HTTPX `0.28.1`,
OpenAI `2.44.0`, OpenAI Agents `0.6.9`, pydantic-settings `2.16.3`, and
Uvicorn `0.55.0`, on Python `3.12.10`. The frontend uses the committed npm
lockfile and its Vite/React/TypeScript toolchain.

Phase 1 data is synthetic or imported from explicitly identified classroom
sources; it is not Southwest operational data. Use the data-foundation services
with an explicit environment and seed. Never reset Live, and do not begin
Phase 2 source ingestion or operational agent work from these utilities.