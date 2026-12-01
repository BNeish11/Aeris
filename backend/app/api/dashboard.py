from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import AsyncIterator
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session as DbSession

from backend.app.api.auth import require_session
from backend.app.api.contracts import (
    ApiMeta,
    Environment,
    EnvironmentRequest,
    Page,
    PreviewRequest,
    PreviewResponse,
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
    RuleEvaluation,
    RuleRegistry,
    SourceHealth,
    StateSnapshot,
    ToolInvocation,
    WorkflowRun,
)


router = APIRouter(prefix="/api/v1", tags=["dashboard"])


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
            "actions": {"mutations_enabled": False, "reason": "phase8_deferred"},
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
        return {"meta": _meta(environment, _latest_snapshot(session, environment)), "workflows": [_row(item) for item in workflows], "agents": [_row(item) for item in agent_runs], "tools": [_row(item) for item in tools]}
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
