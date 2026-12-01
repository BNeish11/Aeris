# AERIS

AERIS is an educational airline disruption recovery decision-support MVP. It uses synthetic demonstration data and must not authorize real airline operations.

## Phase 0 status

Phase 0 currently provides:

- A pinned Python 3.12 backend environment in `.venv`.
- A minimal FastAPI health endpoint at `http://localhost:8000/api/v1/system/health`.
- A Vite React/TypeScript shell at `http://localhost:5173`.
- Offline AI configuration defaults and a non-secret environment template.
- No database files, migrations, operational data, model workflow, or consequential actions.

Figma MCP access and the proposed OpenAI model IDs remain verification items. No active OpenAI call is performed by the Phase 0 shell.

## Local setup

### Backend

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
Copy-Item .env.example .env
.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --port 8000
```

### Frontend

```powershell
Set-Location frontend
npm install
npm run dev -- --port 5173
```

The frontend defaults to `http://localhost:8000`. Set `VITE_API_BASE_URL` in `frontend/.env` only when using another local backend address.

## Verification

```powershell
.venv\Scripts\python.exe -c "import sqlite3; print(sqlite3.sqlite_version)"
.venv\Scripts\python.exe -c "from fastapi.testclient import TestClient; from backend.app.main import app; response = TestClient(app).get('/api/v1/system/health'); print(response.status_code, response.json())"
Set-Location frontend
npm run build
```

Phase 1 requires separate authorization. Do not create `live.db` or `test.db` manually; database files belong to the Phase 1 migration process.