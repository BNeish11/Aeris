# AERIS

AERIS is an educational airline disruption recovery decision-support MVP. It uses synthetic demonstration data and must not authorize real airline operations.

## Phase 0 status

Phase 0 currently provides:

- A pinned Python 3.12 backend environment in `.venv`.
- A minimal FastAPI health endpoint at `http://localhost:8001/api/v1/system/health`.
- A Vite React/TypeScript shell at `http://localhost:5173`.
- Offline AI configuration defaults and a non-secret environment template.
- No database files, migrations, operational data, model workflow, or consequential actions.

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

### Frontend

```powershell
Set-Location frontend
npm install
npm run dev -- --port 5173
```

The frontend uses relative `/api` requests, which the Vite proxy forwards to `http://127.0.0.1:8001`. Set `VITE_API_BASE_URL` in `frontend/.env` only when using another local backend address.

## Verification

```powershell
.venv\Scripts\python.exe -m pip check
.venv\Scripts\python.exe -m unittest discover -s backend\tests -p "test_*.py"
.venv\Scripts\python.exe -c "import sqlite3; print(sqlite3.sqlite_version)"
.venv\Scripts\python.exe -c "from fastapi.testclient import TestClient; from backend.app.main import app; response = TestClient(app).get('/api/v1/system/health'); print(response.status_code, response.json())"
Set-Location frontend
npm run lint
npm run build
```

Verified Phase 0 backend pins are FastAPI `0.115.12`, HTTPX `0.28.1`,
OpenAI `2.44.0`, OpenAI Agents `0.6.9`, pydantic-settings `2.16.3`, and
Uvicorn `0.55.0`, on Python `3.12.10`. The frontend uses the committed npm
lockfile and its Vite/React/TypeScript toolchain.

Phase 1 requires separate authorization. Do not create `live.db` or `test.db`
manually; database files belong to the Phase 1 migration process.