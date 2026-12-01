from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class EventContext(BaseModel):
    model_config = ConfigDict(frozen=True)

    mode: Literal["live", "test"]
    event_id: str = Field(min_length=1)
    event_version: str = Field(min_length=1)
    snapshot_id: str = Field(min_length=1)
    evidence_ids: tuple[str, ...] = ()


class ImpactAssessment(BaseModel):
    affected_ids: tuple[str, ...] = ()
    bottlenecks: tuple[str, ...] = ()
    downstream_impacts: tuple[str, ...] = ()
    uncertainty: tuple[str, ...] = ()
    evidence_ids: tuple[str, ...] = ()


class CandidateReview(BaseModel):
    candidate_ids: tuple[str, ...] = ()
    tradeoffs: dict[str, str] = Field(default_factory=dict)
    risks: tuple[str, ...] = ()
    rationale: str = ""
    missing_facts: tuple[str, ...] = ()


class ConsolidatedRecommendation(BaseModel):
    eligible_candidate_ids: tuple[str, ...] = ()
    explanation: str
    alternatives: tuple[str, ...] = ()
    escalation_flags: tuple[str, ...] = ()
    execution_mode: Literal["offline", "active"]
    executable: bool = False


class WorkflowInput(BaseModel):
    context: EventContext
    impact: ImpactAssessment
    candidate_review: CandidateReview
