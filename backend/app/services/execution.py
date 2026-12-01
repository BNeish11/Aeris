"""Phase 8 approval, simulated execution, task, and audit workflows."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Mapping, Sequence
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.agents.contracts import EventContext
from backend.app.models import (
    Aircraft,
    AuditEvent,
    CandidatePlan,
    CrewMember,
    Decision,
    ExecutionTask,
    Flight,
    AnalysisRun,
    OperationalHealthScore,
    PassengerGroup,
    Recommendation,
    RecoveryResource,
    SimulatedMutation,
    StateSnapshot,
)
from backend.app.services.compliance_scoring import (
    DEFAULT_RULES,
    evaluate_candidate,
    calculate_health,
    persist_health,
)
from backend.app.workflows.ai_controller import AIWorkflowController


class ExecutionError(Exception):
    """Base error for a rejected Phase 8 mutation."""


class AuthorizationError(ExecutionError):
    pass


class ConflictError(ExecutionError):
    pass


class ValidationError(ExecutionError):
    pass


@dataclass(frozen=True)
class WorkflowContext:
    environment: str
    snapshot_id: str
    event_id: str | None
    candidate_version: int


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _audit(
    session: Session,
    *,
    environment: str,
    action: str,
    actor: str,
    outcome: str,
    details: Mapping[str, Any],
) -> AuditEvent:
    event = AuditEvent(
        id=uuid4().hex,
        environment=environment,
        action=action,
        created_at=_now(),
        details={"actor": actor, "outcome": outcome, **dict(details)},
    )
    session.add(event)
    return event


def _require_coo(actor: str) -> None:
    if actor != "coo":
        raise AuthorizationError("coo_authorization_required")


def _snapshot(session: Session, environment: str, snapshot_id: str | None = None) -> StateSnapshot:
    snapshot = session.get(StateSnapshot, snapshot_id) if snapshot_id else session.scalar(
        select(StateSnapshot)
        .where(StateSnapshot.environment == environment)
        .order_by(StateSnapshot.created_at.desc())
    )
    if snapshot is None or snapshot.environment != environment:
        raise ConflictError("snapshot_environment_conflict")
    return snapshot


def _candidate_facts(candidate: CandidatePlan) -> dict[str, object]:
    facts = candidate.details.get("compliance_facts", {})
    if not isinstance(facts, dict):
        raise ValidationError("compliance_facts_must_be_an_object")
    return facts


def _candidate_version(candidate: CandidatePlan) -> int:
    value = candidate.details.get("candidate_version", 1)
    if not isinstance(value, int) or value < 1:
        raise ValidationError("invalid_candidate_version")
    return value


def _recommendation_context(
    session: Session,
    recommendation: Recommendation,
    candidate: CandidatePlan,
) -> WorkflowContext:
    snapshot = _snapshot(session, recommendation.environment, recommendation.snapshot_id)
    if recommendation.candidate_plan_id != candidate.id:
        raise ConflictError("recommendation_candidate_conflict")
    return WorkflowContext(
        environment=recommendation.environment,
        snapshot_id=snapshot.id,
        event_id=recommendation.event_id,
        candidate_version=_candidate_version(candidate),
    )


def _revalidate(session: Session, candidate: CandidatePlan) -> None:
    result = evaluate_candidate(
        session,
        candidate,
        facts=_candidate_facts(candidate),
        rules=DEFAULT_RULES,
        evidence=tuple(candidate.details.get("evidence_ids", ())),
    )
    if result.outcome != "Pass" or candidate.status != "eligible":
        raise ValidationError(f"candidate_not_executable:{result.outcome}")


def _find_recommendation(session: Session, recommendation_id: str) -> Recommendation:
    recommendation = session.get(Recommendation, recommendation_id)
    if recommendation is None:
        raise ValidationError("recommendation_not_found")
    return recommendation


def _decision_for_key(session: Session, key: str) -> Decision | None:
    return session.scalar(select(Decision).where(Decision.idempotency_key == key))


def _require_version(recommendation: Recommendation, expected_version: int) -> None:
    if recommendation.version != expected_version:
        raise ConflictError("stale_recommendation_version")


def create_recommendation(
    session: Session,
    *,
    candidate: CandidatePlan,
    environment: str,
    rationale: str = "",
    event_id: str | None = None,
    snapshot_id: str | None = None,
) -> Recommendation:
    """Create a pending recommendation bound to one candidate and snapshot."""
    if environment not in {"live", "test"}:
        raise ValidationError("invalid_environment")
    analysis = session.get(AnalysisRun, candidate.analysis_run_id)
    if analysis is None or analysis.environment != environment:
        raise ConflictError("candidate_environment_conflict")
    snapshot = _snapshot(session, environment, snapshot_id)
    recommendation = Recommendation(
        id=uuid4().hex,
        candidate_plan_id=candidate.id,
        environment=environment,
        event_id=event_id,
        snapshot_id=snapshot.id,
        candidate_version=_candidate_version(candidate),
        version=1,
        status="pending",
        rationale=rationale,
        details={"rule_version": "phase5-1"},
        created_at=_now(),
        updated_at=_now(),
    )
    session.add(recommendation)
    _audit(
        session,
        environment=environment,
        action="recommendation_created",
        actor="system",
        outcome="pending",
        details={"recommendation_id": recommendation.id, "candidate_id": candidate.id, "snapshot_id": snapshot.id},
    )
    return recommendation


def _mutate(
    session: Session,
    *,
    recommendation: Recommendation,
    candidate: CandidatePlan,
    outcome: str,
    actor: str,
    reason: str,
    expected_version: int,
    idempotency_key: str,
) -> Decision:
    _require_coo(actor)
    if not reason.strip():
        raise ValidationError("decision_reason_required")
    prior = _decision_for_key(session, idempotency_key)
    if prior is not None:
        return prior
    _require_version(recommendation, expected_version)
    if recommendation.status not in {"pending", "escalated"}:
        raise ConflictError(f"recommendation_not_decidable:{recommendation.status}")
    context = _recommendation_context(session, recommendation, candidate)
    if outcome == "approved":
        _revalidate(session, candidate)
    decision = Decision(
        id=uuid4().hex,
        recommendation_id=recommendation.id,
        outcome=outcome,
        actor=actor,
        reason=reason,
        idempotency_key=idempotency_key,
        expected_version=expected_version,
        created_at=_now(),
        details={"environment": context.environment, "snapshot_id": context.snapshot_id, "candidate_version": context.candidate_version},
    )
    recommendation.status = outcome
    recommendation.updated_at = _now()
    session.add(decision)
    _audit(
        session,
        environment=context.environment,
        action=f"recommendation_{outcome}",
        actor=actor,
        outcome=outcome,
        details={
            "recommendation_id": recommendation.id,
            "candidate_id": candidate.id,
            "candidate_version": context.candidate_version,
            "snapshot_id": context.snapshot_id,
            "rule_version": candidate.details.get("rule_version", "phase5-1"),
            "decision": outcome,
            "rationale": reason,
            "idempotency_key": idempotency_key,
        },
    )
    return decision


def decide_recommendation(
    session: Session,
    *,
    recommendation_id: str,
    outcome: str,
    actor: str,
    reason: str,
    expected_version: int,
    idempotency_key: str,
) -> Decision:
    if outcome not in {"approved", "rejected", "escalated"}:
        raise ValidationError("invalid_decision_outcome")
    recommendation = _find_recommendation(session, recommendation_id)
    candidate = session.get(CandidatePlan, recommendation.candidate_plan_id)
    if candidate is None:
        raise ValidationError("candidate_not_found")
    return _mutate(
        session,
        recommendation=recommendation,
        candidate=candidate,
        outcome=outcome,
        actor=actor,
        reason=reason,
        expected_version=expected_version,
        idempotency_key=idempotency_key,
    )


def modify_recommendation(
    session: Session,
    *,
    recommendation_id: str,
    actor: str,
    reason: str,
    expected_version: int,
    idempotency_key: str,
    details: Mapping[str, Any],
) -> Recommendation:
    _require_coo(actor)
    if not reason.strip():
        raise ValidationError("modification_reason_required")
    prior = _decision_for_key(session, idempotency_key)
    if prior is not None:
        return _find_recommendation(session, recommendation_id)
    recommendation = _find_recommendation(session, recommendation_id)
    _require_version(recommendation, expected_version)
    if recommendation.status not in {"pending", "escalated", "rejected"}:
        raise ConflictError(f"recommendation_not_modifiable:{recommendation.status}")
    candidate = session.get(CandidatePlan, recommendation.candidate_plan_id)
    if candidate is None:
        raise ValidationError("candidate_not_found")
    candidate.details = {**candidate.details, **dict(details), "candidate_version": _candidate_version(candidate) + 1}
    candidate.status = "eligible"
    recommendation.status = "superseded"
    recommendation.updated_at = _now()
    replacement = create_recommendation(
        session,
        candidate=candidate,
        environment=recommendation.environment,
        rationale=reason,
        event_id=recommendation.event_id,
        snapshot_id=recommendation.snapshot_id,
    )
    replacement.version = recommendation.version + 1
    session.add(
        Decision(
            id=uuid4().hex,
            recommendation_id=recommendation.id,
            outcome="modified",
            actor=actor,
            reason=reason,
            idempotency_key=idempotency_key,
            expected_version=expected_version,
            created_at=_now(),
            details={"replacement_id": replacement.id},
        )
    )
    _audit(
        session,
        environment=recommendation.environment,
        action="recommendation_modified",
        actor=actor,
        outcome="superseded",
        details={"recommendation_id": recommendation.id, "replacement_id": replacement.id, "rationale": reason, "before": {"version": expected_version}, "after": {"version": replacement.version}},
    )
    return replacement


def send_to_department(
    session: Session,
    *,
    recommendation_id: str,
    actor: str,
    reason: str,
    expected_version: int,
    idempotency_key: str,
    department: str,
) -> list[ExecutionTask]:
    _require_coo(actor)
    if not reason.strip() or not department.strip():
        raise ValidationError("department_and_reason_required")
    if _decision_for_key(session, idempotency_key):
        return list(session.scalars(select(ExecutionTask).where(ExecutionTask.recommendation_id == recommendation_id)).all())
    recommendation = _find_recommendation(session, recommendation_id)
    _require_version(recommendation, expected_version)
    if recommendation.status not in {"approved", "executing"}:
        raise ConflictError("recommendation_must_be_approved")
    task = ExecutionTask(
        id=uuid4().hex,
        recommendation_id=recommendation_id,
        environment=recommendation.environment,
        department=department,
        status="pending",
        dependencies=[],
        blockers=[],
        completion_evidence=[],
        progress=0,
        created_at=_now(),
        updated_at=_now(),
    )
    session.add(task)
    session.add(Decision(id=uuid4().hex, recommendation_id=recommendation_id, outcome="assigned", actor=actor, reason=reason, idempotency_key=idempotency_key, expected_version=expected_version, created_at=_now(), details={"department": department}))
    _audit(session, environment=recommendation.environment, action="department_assigned", actor=actor, outcome="assigned", details={"recommendation_id": recommendation_id, "task_id": task.id, "department": department, "rationale": reason})
    return [task]


def _health(session: Session, environment: str, snapshot: StateSnapshot) -> OperationalHealthScore:
    flights = session.scalars(select(Flight)).all()
    aircraft = session.scalars(select(Aircraft)).all()
    crew = session.scalars(select(CrewMember)).all()
    passengers = session.scalars(select(PassengerGroup)).all()
    resources = session.scalars(select(RecoveryResource)).all()
    areas = {
        "F": (sum(f.status in {"scheduled", "operating", "completed"} for f in flights), len(flights), bool(flights)),
        "A": (len(aircraft), len(aircraft), bool(aircraft)),
        "C": (sum(member.duty_hours_remaining > 0 for member in crew), len(crew), bool(crew)),
        "P": (len(passengers), len(passengers), bool(passengers)),
        "W": (1, 1, True),
        "R": (sum(resource.available > 0 for resource in resources), len(resources), bool(resources)),
    }
    result = calculate_health(areas)
    row = persist_health(session, environment=environment, snapshot_id=snapshot.id, measurement_window="simulated-execution", result=result)
    return row


def execute_recommendation(
    session: Session,
    *,
    recommendation_id: str,
    actor: str,
    reason: str,
    expected_version: int,
    idempotency_key: str,
) -> Recommendation:
    _require_coo(actor)
    if not reason.strip():
        raise ValidationError("execution_reason_required")
    prior = _decision_for_key(session, idempotency_key)
    if prior is not None:
        return _find_recommendation(session, recommendation_id)
    recommendation = _find_recommendation(session, recommendation_id)
    _require_version(recommendation, expected_version)
    if recommendation.status != "approved":
        raise ConflictError(f"recommendation_not_executable:{recommendation.status}")
    candidate = session.get(CandidatePlan, recommendation.candidate_plan_id)
    if candidate is None:
        raise ValidationError("candidate_not_found")
    _revalidate(session, candidate)
    snapshot = _snapshot(session, recommendation.environment, recommendation.snapshot_id)
    recommendation.status = "executing"
    recommendation.updated_at = _now()
    effects = candidate.details.get("simulated_effects", [])
    if not isinstance(effects, list):
        raise ValidationError("simulated_effects_must_be_a_list")
    for effect in effects:
        if not isinstance(effect, dict) or effect.get("entity_type") != "flight":
            raise ValidationError("unsupported_simulated_effect")
        flight = session.get(Flight, effect.get("entity_id"))
        if flight is None:
            raise ValidationError("simulated_flight_not_found")
        before = {"status": flight.status}
        after = {"status": str(effect.get("status", "operating"))}
        flight.status = after["status"]
        session.add(SimulatedMutation(id=uuid4().hex, recommendation_id=recommendation.id, environment=recommendation.environment, entity_type="flight", entity_id=flight.id, before=before, after=after, status="applied", created_at=_now()))
    health = _health(session, recommendation.environment, snapshot)
    recommendation.status = "completed"
    recommendation.updated_at = _now()
    decision = Decision(id=uuid4().hex, recommendation_id=recommendation.id, outcome="executed", actor=actor, reason=reason, idempotency_key=idempotency_key, expected_version=expected_version, created_at=_now(), details={"health_score_id": health.id, "snapshot_id": snapshot.id})
    session.add(decision)
    _audit(session, environment=recommendation.environment, action="simulated_execution_completed", actor=actor, outcome="completed", details={"recommendation_id": recommendation.id, "snapshot_id": snapshot.id, "rule_version": candidate.details.get("rule_version", "phase5-1"), "rationale": reason, "before": {"status": "approved"}, "after": {"status": "completed", "health_score_id": health.id}})
    return recommendation


def update_task(
    session: Session,
    *,
    task_id: str,
    actor: str,
    status: str,
    evidence: Sequence[str],
    blocker: str | None = None,
) -> ExecutionTask:
    _require_coo(actor)
    task = session.get(ExecutionTask, task_id)
    if task is None:
        raise ValidationError("task_not_found")
    if status not in {"pending", "in_progress", "blocked", "completed"}:
        raise ValidationError("invalid_task_status")
    before = {"status": task.status, "progress": task.progress}
    task.status = status
    task.progress = 100 if status == "completed" else 0 if status == "pending" else 50
    task.completion_evidence = [*task.completion_evidence, *evidence]
    if blocker:
        task.blockers = [*task.blockers, blocker]
    task.updated_at = _now()
    recommendation = session.get(Recommendation, task.recommendation_id)
    if recommendation is None:
        raise ValidationError("recommendation_not_found")
    _audit(session, environment=task.environment, action="execution_task_updated", actor=actor, outcome=status, details={"task_id": task.id, "recommendation_id": task.recommendation_id, "before": before, "after": {"status": task.status, "progress": task.progress}, "evidence": list(evidence), "blocker": blocker})
    return task


def request_analysis(session: Session, *, candidate: CandidatePlan, environment: str, actor: str) -> Recommendation:
    _require_coo(actor)
    analysis = session.get(AnalysisRun, candidate.analysis_run_id)
    if analysis is None or analysis.environment != environment:
        raise ConflictError("candidate_environment_conflict")
    snapshot = _snapshot(session, environment)
    workflow = AIWorkflowController(session)
    workflow.run_offline(
        EventContext(
            mode=environment,
            event_id=f"phase8-analysis:{candidate.id}",
            event_version=str(_candidate_version(candidate)),
            snapshot_id=snapshot.id,
            evidence_ids=tuple(candidate.details.get("evidence_ids", ())),
        ),
        candidate_ids=(candidate.id,),
    )
    recommendation = create_recommendation(session, candidate=candidate, environment=environment, snapshot_id=snapshot.id, rationale="Bounded offline analysis requested by COO")
    _audit(session, environment=environment, action="analysis_requested", actor=actor, outcome="completed", details={"candidate_id": candidate.id, "snapshot_id": snapshot.id, "execution_mode": "offline", "model_calls": 0})
    return recommendation
