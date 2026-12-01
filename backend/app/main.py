from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .config import settings
from .api.auth import router as auth_router
from .api.dashboard import router as dashboard_router


class HealthResponse(BaseModel):
    service: str
    version: str
    status: str
    phase: str
    ai_execution_mode: str
    timestamp: datetime


app = FastAPI(title=settings.app_name, version=settings.app_version)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["*"],
    allow_credentials=True,
)

app.include_router(auth_router)
app.include_router(dashboard_router)


@app.get("/api/v1/system/health", response_model=HealthResponse)
def get_health() -> HealthResponse:
    return HealthResponse(
        service=settings.app_name,
        version=settings.app_version,
        status="ok",
        phase="0-bootstrap",
        ai_execution_mode=settings.ai_execution_mode,
        timestamp=datetime.now(timezone.utc),
    )