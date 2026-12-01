from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import AsyncIterator
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session as DbSession

from backend.app.api.auth import require_session
from backend.app.config import settings as app_settings
from backend.app.api.contracts import (
    ApiMeta,
    AnalysisRequest,
    CommandConfirmRequest,
    DepartmentDispatchRequest,
    Environment,
    EnvironmentRequest,
    Page,
    PreviewRequest,
    PreviewResponse,
    RecommendationActionRequest,
    RecommendationModifyRequest,
    ResetRequest,
    TaskUpdateRequest,
)
from backend.app.db.engines import create_engine_for
from backend.app.models import (
    AgentRun,
    Aircraft,
    AuditEvent,
    CandidatePlan,
    CrewMember,
    ExecutionTask,
    Flight,
    OperationalEvent,
    OperationalHealthScore,
    PassengerGroup,
    RecoveryResource,
    Recommendation,
    RuleEvaluation,
    RuleRegistry,
    SourceHealth,
    StateSnapshot,
    ToolInvocation,
    WorkflowRun,
)
from backend.app.services.data_foundation import reset_test_database
from backend.app.agents.factory import APPROVED_AGENTS
from backend.app.agents.contracts import EventContext
from backend.app.workflows.activity import activity_log
from backend.app.workflows.active_model import build_active_model
from backend.app.workflows.ai_controller import (
    AIWorkflowController,
    DuplicateWorkflowError,
    WorkflowLimitError,
)
from backend.app.services.execution import (
    AuthorizationError,
    ConflictError,
    ExecutionError,
    ValidationError,
    decide_recommendation,
    execute_recommendation,
    modify_recommendation,
    request_analysis,
    send_to_department,
    update_task,
)


router = APIRouter(prefix="/api/v1", tags=["dashboard"])


class ActiveAnalysisRequest(BaseModel):
    environment: Environment = "test"
    event_id: str
    approve_model_calls: bool = False


def _db(environment: Environment) -> DbSession:
    database_path = Path.cwd() / f"{environment}.db"
    if not database_path.exists():
        raise HTTPException(status_code=503, detail="operational_data_unavailable")
    engine = create_engine_for(environment)
    return DbSession(engine)


def _close(session: DbSession) -> None:
    engine = session.get_bind()
    session.close()
    engine.dispose()


def _latest_snapshot(session: DbSession, environment: Environment) -> StateSnapshot | None:
    return session.scalar(
        select(StateSnapshot)
        .where(StateSnapshot.environment == environment)
        .order_by(StateSnapshot.created_at.desc())
    )


def _meta(environment: Environment, snapshot: StateSnapshot | None) -> ApiMeta:
    return ApiMeta(
        environment=environment,
        snapshot_id=snapshot.id if snapshot else None,
        updated_at=snapshot.created_at if snapshot else None,
        stale=snapshot is None,
    )


def _row(model: Any, *, omit: set[str] | None = None) -> dict[str, Any]:
    excluded = omit or set()
    return {
        column.name: getattr(model, column.name)
        for column in model.__table__.columns
        if column.name not in excluded
    }


def _page(
    session: DbSession,
    statement: Any,
    *,
    limit: int,
    offset: int,
) -> Page:
    total = session.scalar(select(func.count()).select_from(statement.subquery())) or 0
    rows = session.scalars(statement.limit(limit).offset(offset)).all()
    return Page(items=[_row(item) for item in rows], total=total, limit=limit, offset=offset)


def _authenticated(_: object = Depends(require_session)) -> object:
    return _


@router.get("/overview", dependencies=[Depends(_authenticated)])
def overview(environment: Environment = Query("test")) -> dict[str, Any]:
    session = _db(environment)
    try:
        snapshot = _latest_snapshot(session, environment)
        health = session.scalar(
            select(OperationalHealthScore)
            .where(OperationalHealthScore.environment == environment)
            .order_by(OperationalHealthScore.created_at.desc())
        )
        events = session.scalars(
            select(OperationalEvent)
            .where(OperationalEvent.environment == environment)
            .order_by(OperationalEvent.detected_at.desc())
            .limit(10)
        ).all()
        updates = session.scalars(
            select(AuditEvent)
            .where(AuditEvent.environment == environment)
            .order_by(AuditEvent.created_at.desc())
            .limit(10)
        ).all()
        return {
            "meta": _meta(environment, snapshot),
            "summary": snapshot.counts if snapshot else {},
            "health": _row(health) if health else None,
            "events": [_row(event) for event in events],
            "updates": [_row(update) for update in updates],
        }
    finally:
        _close(session)


@router.get("/operations/{resource}", dependencies=[Depends(_authenticated)])
def operations(
    resource: str,
    environment: Environment = Query("test"),
    search: str | None = Query(None, max_length=120),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> dict[str, Any]:
    models = {
        "flights": Flight,
        "aircraft": Aircraft,
        "crew": CrewMember,
        "passengers": PassengerGroup,
        "resources": RecoveryResource,
    }
    model = models.get(resource)
    if model is None:
        raise HTTPException(status_code=404, detail="operation_resource_not_found")
    session = _db(environment)
    try:
        statement = select(model).order_by(model.id)
        if search:
            statement = statement.where(model.id.ilike(f"%{search}%"))
        snapshot = _latest_snapshot(session, environment)
        result = _page(session, statement, limit=limit, offset=offset)
        return {"meta": _meta(environment, snapshot), "data": result.model_dump()}
    finally:
        _close(session)


@router.get("/disruptions", dependencies=[Depends(_authenticated)])
def disruptions(
    environment: Environment = Query("test"),
    severity: str | None = Query(None),
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> dict[str, Any]:
    session = _db(environment)
    try:
        statement = select(OperationalEvent).where(OperationalEvent.environment == environment)
        if severity:
            statement = statement.where(OperationalEvent.severity == severity)
        if status:
            statement = statement.where(OperationalEvent.status == status)
        statement = statement.order_by(OperationalEvent.detected_at.desc())
        result = _page(session, statement, limit=limit, offset=offset)
        return {"meta": _meta(environment, _latest_snapshot(session, environment)), "data": result.model_dump()}
    finally:
        _close(session)


@router.get("/recovery", dependencies=[Depends(_authenticated)])
def recovery(environment: Environment = Query("test")) -> dict[str, Any]:
    session = _db(environment)
    try:
        candidates = session.scalars(select(CandidatePlan).order_by(CandidatePlan.id)).all()
        return {
            "meta": _meta(environment, _latest_snapshot(session, environment)),
            "plans": [_row(candidate) for candidate in candidates],
            "recommendations": [
                _row(item)
                for item in session.scalars(
                    select(Recommendation).where(Recommendation.environment == environment).order_by(Recommendation.updated_at.desc())
                ).all()
            ],
            "actions": {"mutations_enabled": True, "reason": "backend_revalidated"},
        }
    finally:
        _close(session)


@router.get("/progress", dependencies=[Depends(_authenticated)])
def progress(environment: Environment = Query("test")) -> dict[str, Any]:
    session = _db(environment)
    try:
        tasks = session.scalars(select(ExecutionTask).order_by(ExecutionTask.id)).all()
        health = session.scalars(
            select(OperationalHealthScore)
            .where(OperationalHealthScore.environment == environment)
            .order_by(OperationalHealthScore.created_at.desc())
            .limit(20)
        ).all()
        return {
            "meta": _meta(environment, _latest_snapshot(session, environment)),
            "tasks": [_row(task) for task in tasks],
            "operational_trend": [_row(item) for item in health],
        }
    finally:
        _close(session)


@router.get("/analytics", dependencies=[Depends(_authenticated)])
def analytics(environment: Environment = Query("test")) -> dict[str, Any]:
    session = _db(environment)
    try:
        snapshots = session.scalars(
            select(StateSnapshot)
            .where(StateSnapshot.environment == environment)
            .order_by(StateSnapshot.created_at.desc())
            .limit(100)
        ).all()
        scores = session.scalars(
            select(OperationalHealthScore)
            .where(OperationalHealthScore.environment == environment)
            .order_by(OperationalHealthScore.created_at.desc())
            .limit(100)
        ).all()
        return {
            "meta": _meta(environment, _latest_snapshot(session, environment)),
            "snapshots": [_row(item) for item in snapshots],
            "health_scores": [_row(item) for item in scores],
        }
    finally:
        _close(session)


@router.get("/audit", dependencies=[Depends(_authenticated)])
def audit(environment: Environment = Query("test"), limit: int = Query(100, ge=1, le=500)) -> dict[str, Any]:
    session = _db(environment)
    try:
        rows = session.scalars(
            select(AuditEvent).where(AuditEvent.environment == environment).order_by(AuditEvent.created_at.desc()).limit(limit)
        ).all()
        return {"meta": _meta(environment, _latest_snapshot(session, environment)), "items": [_row(item) for item in rows]}
    finally:
        _close(session)


@router.get("/agents", dependencies=[Depends(_authenticated)])
def agents(environment: Environment = Query("test")) -> dict[str, Any]:
    session = _db(environment)
    try:
        workflows = session.scalars(select(WorkflowRun).where(WorkflowRun.environment == environment).order_by(WorkflowRun.started_at.desc())).all()
        workflow_ids = [item.id for item in workflows]
        agent_runs = session.scalars(select(AgentRun).where(AgentRun.workflow_run_id.in_(workflow_ids))).all() if workflow_ids else []
        tools = session.scalars(select(ToolInvocation).where(ToolInvocation.workflow_run_id.in_(workflow_ids))).all() if workflow_ids else []
        configured_agents = [
            {
                "id": configuration.role,
                "role": configuration.role,
                "model": configuration.model,
                "reasoning": configuration.reasoning,
                "status": "ready",
                "execution_mode": "offline",
                "environment": environment,
            }
            for configuration in APPROVED_AGENTS
        ]
        return {"meta": _meta(environment, _latest_snapshot(session, environment)), "workflows": [_row(item) for item in workflows], "agents": [_row(item) for item in agent_runs], "configured_agents": configured_agents, "tools": [_row(item) for item in tools]}
    finally:
        _close(session)


@router.get("/settings", dependencies=[Depends(_authenticated)])
def settings(environment: Environment = Query("test")) -> dict[str, Any]:
    session = _db(environment)
    try:
        rules = session.scalars(select(RuleRegistry).order_by(RuleRegistry.id)).all()
        sources = session.scalars(select(SourceHealth).where(SourceHealth.environment == environment)).all()
        return {"meta": _meta(environment, _latest_snapshot(session, environment)), "rules": [_row(item) for item in rules], "sources": [_row(item) for item in sources], "editable": False}
    finally:
        _close(session)


def _phase8_failure(exc: ExecutionError) -> HTTPException:
    if isinstance(exc, AuthorizationError):
        return HTTPException(status_code=403, detail={"code": "authorization_required", "message": str(exc)})
    if isinstance(exc, ConflictError):
        return HTTPException(status_code=409, detail={"code": "stale_or_conflicting_request", "message": str(exc)})
    return HTTPException(status_code=422, detail={"code": "phase8_validation_failed", "message": str(exc)})


def _phase8_recommendation(session: DbSession, recommendation_id: str, environment: Environment) -> Recommendation:
    recommendation = session.get(Recommendation, recommendation_id)
    if recommendation is None:
        raise HTTPException(status_code=404, detail="recommendation_not_found")
    if recommendation.environment != environment:
        raise HTTPException(status_code=409, detail="cross_environment_mutation")
    return recommendation


@router.post("/recovery/{recommendation_id}/approve", dependencies=[Depends(_authenticated)])
def approve_recovery(
    recommendation_id: str,
    payload: RecommendationActionRequest,
    auth: object = Depends(require_session),
) -> dict[str, Any]:
    session = _db(payload.environment)
    try:
        recommendation = _phase8_recommendation(session, recommendation_id, payload.environment)
        decision = decide_recommendation(session, recommendation_id=recommendation.id, outcome="approved", actor=auth.actor, reason=payload.reason, expected_version=payload.expected_version, idempotency_key=payload.idempotency_key)
        session.commit()
        return {"recommendation": _row(recommendation), "decision": _row(decision)}
    except ExecutionError as exc:
        session.rollback()
        raise _phase8_failure(exc) from exc
    finally:
        _close(session)


@router.post("/recovery/{recommendation_id}/reject", dependencies=[Depends(_authenticated)])
def reject_recovery(recommendation_id: str, payload: RecommendationActionRequest, auth: object = Depends(require_session)) -> dict[str, Any]:
    session = _db(payload.environment)
    try:
        recommendation = _phase8_recommendation(session, recommendation_id, payload.environment)
        decision = decide_recommendation(session, recommendation_id=recommendation.id, outcome="rejected", actor=auth.actor, reason=payload.reason, expected_version=payload.expected_version, idempotency_key=payload.idempotency_key)
        session.commit()
        return {"recommendation": _row(recommendation), "decision": _row(decision)}
    except ExecutionError as exc:
        session.rollback()
        raise _phase8_failure(exc) from exc
    finally:
        _close(session)


@router.post("/recovery/{recommendation_id}/escalate", dependencies=[Depends(_authenticated)])
def escalate_recovery(recommendation_id: str, payload: RecommendationActionRequest, auth: object = Depends(require_session)) -> dict[str, Any]:
    session = _db(payload.environment)
    try:
        recommendation = _phase8_recommendation(session, recommendation_id, payload.environment)
        decision = decide_recommendation(session, recommendation_id=recommendation.id, outcome="escalated", actor=auth.actor, reason=payload.reason, expected_version=payload.expected_version, idempotency_key=payload.idempotency_key)
        session.commit()
        return {"recommendation": _row(recommendation), "decision": _row(decision)}
    except ExecutionError as exc:
        session.rollback()
        raise _phase8_failure(exc) from exc
    finally:
        _close(session)


@router.post("/recovery/{recommendation_id}/modify", dependencies=[Depends(_authenticated)])
def modify_recovery(recommendation_id: str, payload: RecommendationModifyRequest, auth: object = Depends(require_session)) -> dict[str, Any]:
    session = _db(payload.environment)
    try:
        _phase8_recommendation(session, recommendation_id, payload.environment)
        replacement = modify_recommendation(session, recommendation_id=recommendation_id, actor=auth.actor, reason=payload.reason, expected_version=payload.expected_version, idempotency_key=payload.idempotency_key, details=payload.details)
        session.commit()
        return {"recommendation": _row(replacement)}
    except ExecutionError as exc:
        session.rollback()
        raise _phase8_failure(exc) from exc
    finally:
        _close(session)


@router.post("/recovery/{recommendation_id}/execute", dependencies=[Depends(_authenticated)])
def execute_recovery(recommendation_id: str, payload: RecommendationActionRequest, auth: object = Depends(require_session)) -> dict[str, Any]:
    session = _db(payload.environment)
    try:
        _phase8_recommendation(session, recommendation_id, payload.environment)
        recommendation = execute_recommendation(session, recommendation_id=recommendation_id, actor=auth.actor, reason=payload.reason, expected_version=payload.expected_version, idempotency_key=payload.idempotency_key)
        session.commit()
        return {"recommendation": _row(recommendation)}
    except ExecutionError as exc:
        session.rollback()
        raise _phase8_failure(exc) from exc
    finally:
        _close(session)


@router.post("/recovery/{recommendation_id}/send-to-department", dependencies=[Depends(_authenticated)])
def dispatch_recovery(recommendation_id: str, payload: DepartmentDispatchRequest, auth: object = Depends(require_session)) -> dict[str, Any]:
    session = _db(payload.environment)
    try:
        _phase8_recommendation(session, recommendation_id, payload.environment)
        tasks = send_to_department(session, recommendation_id=recommendation_id, actor=auth.actor, reason=payload.reason, expected_version=payload.expected_version, idempotency_key=payload.idempotency_key, department=payload.department)
        session.commit()
        return {"tasks": [_row(task) for task in tasks]}
    except ExecutionError as exc:
        session.rollback()
        raise _phase8_failure(exc) from exc
    finally:
        _close(session)


@router.post("/recovery/request-analysis", dependencies=[Depends(_authenticated)])
def analysis_request(payload: AnalysisRequest, auth: object = Depends(require_session)) -> dict[str, Any]:
    session = _db(payload.environment)
    try:
        candidate = session.get(CandidatePlan, payload.candidate_id)
        if candidate is None:
            raise HTTPException(status_code=404, detail="candidate_not_found")
        recommendation = request_analysis(session, candidate=candidate, environment=payload.environment, actor=auth.actor)
        recommendation.rationale = payload.reason
        session.commit()
        return {"recommendation": _row(recommendation)}
    except ExecutionError as exc:
        session.rollback()
        raise _phase8_failure(exc) from exc
    finally:
        _close(session)


@router.post("/progress/tasks/{task_id}", dependencies=[Depends(_authenticated)])
def task_update(task_id: str, payload: TaskUpdateRequest, auth: object = Depends(require_session)) -> dict[str, Any]:
    session = _db(payload.environment)
    try:
        task = update_task(session, task_id=task_id, actor=auth.actor, status=payload.status, evidence=payload.evidence, blocker=payload.blocker)
        session.commit()
        return {"task": _row(task)}
    except ExecutionError as exc:
        session.rollback()
        raise _phase8_failure(exc) from exc
    finally:
        _close(session)


@router.post("/scenarios/reset", dependencies=[Depends(_authenticated)])
def reset_scenario(payload: ResetRequest, auth: object = Depends(require_session)) -> dict[str, Any]:
    root = Path.cwd()
    snapshot_id = reset_test_database(root=root, seed=payload.seed or 20261130, scenario=payload.scenario)
    audit_session = _db("test")
    try:
        _audit = AuditEvent(id=uuid4().hex, environment="test", action="test_environment_reset", created_at=datetime.now(timezone.utc), details={"actor": auth.actor, "outcome": "reset", "snapshot_id": snapshot_id, "retains_audit": True})
        audit_session.add(_audit)
        audit_session.commit()
    finally:
        _close(audit_session)
    return {"environment": "test", "snapshot_id": snapshot_id, "scenario": payload.scenario or "weather_ground_stop", "audit_retained": True}


@router.post("/commands/preview", response_model=PreviewResponse, dependencies=[Depends(_authenticated)])
def command_preview(payload: PreviewRequest) -> PreviewResponse:
    lowered = payload.text.lower()
    consequential = any(word in lowered for word in ("approve", "reject", "execute", "assign", "cancel", "send"))
    intent_type = "consequential" if consequential else "analysis" if any(word in lowered for word in ("analyze", "compare", "assess", "why")) else "information"
    return PreviewResponse(
        meta=ApiMeta(environment=payload.environment, updated_at=datetime.now(timezone.utc), provenance="command-preview"),
        intent_type=intent_type,
        interpretation="The request was classified without starting a workflow or changing operational state.",
        requires_confirmation=consequential,
        target_id=payload.target_id,
    )


@router.post("/commands/confirm", dependencies=[Depends(_authenticated)])
def command_confirm(payload: CommandConfirmRequest, auth: object = Depends(require_session)) -> dict[str, Any]:
    lowered = payload.text.lower()
    if not any(word in lowered for word in ("approve", "reject", "execute", "assign", "send", "escalate")):
        return {"confirmed": True, "intent_type": "information", "message": "The confirmed request did not require a consequential mutation."}
    session = _db(payload.environment)
    try:
        recommendation = _phase8_recommendation(session, payload.target_id, payload.environment)
        action = "approved" if "approve" in lowered else "rejected" if "reject" in lowered else "escalated" if "escalate" in lowered else "executed" if "execute" in lowered else "assigned"
        if action == "assigned":
            result: Any = send_to_department(session, recommendation_id=recommendation.id, actor=auth.actor, reason=payload.reason, expected_version=payload.expected_version, idempotency_key=payload.idempotency_key, department="network-operations")
            body = {"tasks": [_row(task) for task in result]}
        elif action == "executed":
            body = {"recommendation": _row(execute_recommendation(session, recommendation_id=recommendation.id, actor=auth.actor, reason=payload.reason, expected_version=payload.expected_version, idempotency_key=payload.idempotency_key))}
        else:
            body = {"recommendation": _row(recommendation), "decision": _row(decide_recommendation(session, recommendation_id=recommendation.id, outcome=action, actor=auth.actor, reason=payload.reason, expected_version=payload.expected_version, idempotency_key=payload.idempotency_key))}
        session.commit()
        return {"confirmed": True, **body}
    except ExecutionError as exc:
        session.rollback()
        raise _phase8_failure(exc) from exc
    finally:
        _close(session)


@router.post("/ai/workflows/active", dependencies=[Depends(_authenticated)])
async def run_active_analysis(payload: ActiveAnalysisRequest) -> dict[str, Any]:
    if app_settings.ai_execution_mode != "active":
        raise HTTPException(status_code=409, detail="ai_execution_mode_offline")
    if not payload.approve_model_calls:
        raise HTTPException(status_code=400, detail="model_calls_not_approved")
    if not app_settings.openai_api_key:
        raise HTTPException(status_code=503, detail="openai_api_key_missing")
    session = _db(payload.environment)
    try:
        event = session.get(OperationalEvent, payload.event_id)
        if event is None or event.environment != payload.environment:
            raise HTTPException(status_code=404, detail="event_not_found")
        context = EventContext(
            mode=payload.environment,
            event_id=event.id,
            event_version=event.event_version,
            snapshot_id=event.snapshot_id,
        )
        environment = payload.environment

        def record(step: dict[str, Any]) -> None:
            activity_log.record(environment, step)

        record({"type": "workflow_started", "event_id": event.id})
        try:
            recommendation = await AIWorkflowController(session).run_active(
                context,
                model_for_role=lambda name: build_active_model(app_settings.openai_api_key, name),
                on_step=record,
            )
        except DuplicateWorkflowError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except WorkflowLimitError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(
                status_code=502,
                detail=f"active_workflow_failed:{type(exc).__name__}",
            ) from exc
        return {
            "environment": environment,
            "event_id": event.id,
            "execution_mode": recommendation.execution_mode,
            "executable": recommendation.executable,
            "eligible_candidate_ids": list(recommendation.eligible_candidate_ids),
            "explanation": recommendation.explanation,
        }
    finally:
        _close(session)


@router.get("/ai/activity", dependencies=[Depends(_authenticated)])
async def ai_activity_stream(
    request: Request,
    environment: Environment = Query("test"),
    last_event_id: str | None = Query(None, alias="lastEventId"),
) -> StreamingResponse:
    async def stream() -> AsyncIterator[str]:
        cursor = int(last_event_id) if last_event_id and last_event_id.isdigit() else 0
        while not await request.is_disconnected():
            for entry in activity_log.since(environment, cursor):
                cursor = entry["seq"]
                payload = json.dumps(entry, default=str)
                yield f"id: {cursor}\nevent: activity\ndata: {payload}\n\n"
            yield ": heartbeat\n\n"
            await asyncio.sleep(1)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
    )


@router.post("/environment", dependencies=[Depends(_authenticated)])
def change_environment(payload: EnvironmentRequest) -> dict[str, Any]:
    session = _db(payload.environment)
    try:
        snapshot = _latest_snapshot(session, payload.environment)
        return {
            "meta": _meta(payload.environment, snapshot),
            "environment": payload.environment,
            "scenario_id": payload.scenario_id or (snapshot.scenario_id if snapshot else None),
        }
    finally:
        _close(session)


@router.get("/system/events", dependencies=[Depends(_authenticated)])
async def events_stream(
    request: Request,
    environment: Environment = Query("test"),
    last_event_id: str | None = Query(None, alias="lastEventId"),
) -> StreamingResponse:
    async def stream() -> AsyncIterator[str]:
        session = _db(environment)
        try:
            statement = (
                select(OperationalEvent)
                .where(OperationalEvent.environment == environment)
                .order_by(OperationalEvent.detected_at.desc())
                .limit(50)
            )
            for event in reversed(session.scalars(statement).all()):
                if last_event_id and event.id <= last_event_id:
                    continue
                if await request.is_disconnected():
                    return
                payload = json.dumps(_row(event), default=str)
                yield f"id: {environment}:{event.id}\nevent: operational\ndata: {payload}\n\n"
            if not await request.is_disconnected():
                yield ": heartbeat\n\n"
        finally:
            _close(session)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
    )
