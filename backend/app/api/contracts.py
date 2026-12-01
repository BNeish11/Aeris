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


class CommandConfirmRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    environment: Environment
    text: str = Field(min_length=1, max_length=2_000)
    target_id: str = Field(min_length=1, max_length=64)
    expected_version: int = Field(ge=1)
    idempotency_key: str = Field(min_length=8, max_length=120)
    reason: str = Field(min_length=1, max_length=2_000)


class EnvironmentRequest(BaseModel):
    environment: Environment
    scenario_id: str | None = None


class RecommendationActionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    environment: Environment
    expected_version: int = Field(ge=1)
    idempotency_key: str = Field(min_length=8, max_length=120)
    reason: str = Field(min_length=1, max_length=2_000)


class RecommendationModifyRequest(RecommendationActionRequest):
    details: dict[str, Any] = Field(default_factory=dict)


class AnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    environment: Environment
    candidate_id: str = Field(min_length=1, max_length=64)
    reason: str = Field(min_length=1, max_length=2_000)


class DepartmentDispatchRequest(RecommendationActionRequest):
    department: str = Field(min_length=1, max_length=64)


class TaskUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    environment: Environment
    status: Literal["pending", "in_progress", "blocked", "completed"]
    evidence: list[str] = Field(default_factory=list, max_length=50)
    blocker: str | None = Field(default=None, max_length=500)


CrisisScenarioKey = Literal[
    "weather_ground_stop",
    "aircraft_out_of_service",
    "crew_legality_risk",
    "destination_airport_closure",
    "hotel_seat_shortfall",
]


class ResetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    environment: Literal["test"]
    seed: int | None = None
    scenario: CrisisScenarioKey | None = None
