from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


Environment = Literal["live", "test"]


class ApiMeta(BaseModel):
    environment: Environment
    snapshot_id: str | None = None
    updated_at: datetime | None = None
    stale: bool = False
    provenance: str = "persisted"


class ApiError(BaseModel):
    code: str
    message: str
    correlation_id: str
    fields: dict[str, str] = Field(default_factory=dict)


class Page(BaseModel):
    items: list[dict[str, Any]]
    total: int
    limit: int
    offset: int


class PreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    environment: Environment
    target_id: str | None = None
    text: str = Field(min_length=1, max_length=2_000)


class PreviewResponse(BaseModel):
    meta: ApiMeta
    intent_type: Literal["information", "analysis", "consequential"]
    interpretation: str
    requires_confirmation: bool
    executable: bool = False
    target_id: str | None = None


class EnvironmentRequest(BaseModel):
    environment: Environment
    scenario_id: str | None = None


class SessionResponse(BaseModel):
    authenticated: bool
    actor: str | None = None
    role: str | None = None
