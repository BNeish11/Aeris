from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Callable
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.agents.contracts import (
    CandidateReview,
    ConsolidatedRecommendation,
    EventContext,
    ImpactAssessment,
)
from backend.app.agents.factory import APPROVED_AGENTS, build_agent
from backend.app.agents.readonly_tools import ReadOnlyTools
from backend.app.models import AgentRun, ToolInvocation, WorkflowRun


MAX_MODEL_CALLS_PER_WORKFLOW = 15


class DuplicateWorkflowError(RuntimeError):
    pass


class WorkflowLimitError(RuntimeError):
    pass


class AIWorkflowController:
    """Explicit controller with offline parity and no autonomous handoffs."""

    def __init__(self, session: Session, *, max_calls: int = MAX_MODEL_CALLS_PER_WORKFLOW):
        if max_calls < 1 or max_calls > MAX_MODEL_CALLS_PER_WORKFLOW:
            raise ValueError("max_calls must be between 1 and 15")
        self.session = session
        self.max_calls = max_calls

    def run_offline(
        self,
        context: EventContext,
        *,
        candidate_ids: tuple[str, ...] = (),
    ) -> ConsolidatedRecommendation:
        existing = self.session.scalar(
            select(WorkflowRun).where(
                WorkflowRun.environment == context.mode,
                WorkflowRun.event_id == context.event_id,
                WorkflowRun.event_version == context.event_version,
                WorkflowRun.execution_mode == "offline",
                WorkflowRun.status == "completed",
            )
        )
        if existing:
            raise DuplicateWorkflowError("workflow already completed for this event version")
        tools = ReadOnlyTools(self.session, context)
        started = datetime.now(timezone.utc)
        run = WorkflowRun(
            id=uuid4().hex,
            environment=context.mode,
            event_id=context.event_id,
            event_version=context.event_version,
            snapshot_id=context.snapshot_id,
            execution_mode="offline",
            status="running",
            started_at=started,
            call_count=0,
            usage={"offline": True, "model_calls": 0},
        )
        self.session.add(run)
        self.session.flush()
        try:
            tool_started = datetime.now(timezone.utc)
            facts = tools.deterministic_facts()
            self.session.add(
                ToolInvocation(
                    id=uuid4().hex,
                    workflow_run_id=run.id,
                    tool_name="deterministic_facts",
                    status="completed",
                    started_at=tool_started,
                    finished_at=datetime.now(timezone.utc),
                    evidence_ids=list(context.evidence_ids),
                )
            )
            candidates = tools.candidates(candidate_ids)
            eligible = tuple(
                candidate.id for candidate in candidates if candidate.status == "eligible"
            )
            impact = ImpactAssessment(
                affected_ids=tuple(context.evidence_ids),
                bottlenecks=(),
                downstream_impacts=(),
                uncertainty=("offline-deterministic-adapter",),
                evidence_ids=context.evidence_ids,
            )
            review = CandidateReview(
                candidate_ids=tuple(candidate.id for candidate in candidates),
                tradeoffs={candidate.id: candidate.status for candidate in candidates},
                risks=tuple(
                    candidate.id for candidate in candidates if candidate.status != "eligible"
                ),
                rationale="Offline output is a deterministic contract-compatible rehearsal.",
                missing_facts=impact.uncertainty,
            )
            recommendation = ConsolidatedRecommendation(
                eligible_candidate_ids=eligible,
                explanation=(
                    f"Offline deterministic rehearsal for {facts['flight_count']} flights; "
                    "no model call was made."
                ),
                alternatives=tuple(candidate.id for candidate in candidates),
                escalation_flags=review.missing_facts,
                execution_mode="offline",
                executable=False,
            )
            run.status = "completed"
            run.finished_at = datetime.now(timezone.utc)
            run.usage = {
                "offline": True,
                "model_calls": 0,
                "candidate_count": len(candidates),
            }
            self.session.commit()
            return recommendation
        except Exception as exc:
            run.status = "failed"
            run.error = str(exc)
            run.finished_at = datetime.now(timezone.utc)
            self.session.commit()
            raise

    def reserve_call(self, workflow_run: WorkflowRun) -> None:
        if workflow_run.call_count >= self.max_calls:
            raise WorkflowLimitError("workflow model-call limit exhausted")
        workflow_run.call_count += 1

    async def run_active(
        self,
        context: EventContext,
        *,
        model=None,
        model_for_role: Callable[[str], Any] | None = None,
        candidate_ids: tuple[str, ...] = (),
        on_step: Callable[[dict[str, Any]], None] | None = None,
    ) -> ConsolidatedRecommendation:
        """Run the three approved roles against an Agents SDK model.

        Tests inject a single mock model. The live path passes
        `model_for_role` so each role uses its approved model. `on_step`
        receives metadata-only progress events and never reasoning text.
        """

        def emit(**event: Any) -> None:
            if on_step is not None:
                on_step({**event, "call_count": run.call_count, "max_calls": self.max_calls})

        from agents import RunConfig, Runner

        existing = self.session.scalar(
            select(WorkflowRun).where(
                WorkflowRun.environment == context.mode,
                WorkflowRun.event_id == context.event_id,
                WorkflowRun.event_version == context.event_version,
                WorkflowRun.execution_mode == "active",
                WorkflowRun.status == "completed",
            )
        )
        if existing:
            raise DuplicateWorkflowError("workflow already completed for this event version")
        tools = ReadOnlyTools(self.session, context)
        candidates = tools.candidates(candidate_ids)
        run = WorkflowRun(
            id=uuid4().hex,
            environment=context.mode,
            event_id=context.event_id,
            event_version=context.event_version,
            snapshot_id=context.snapshot_id,
            execution_mode="active",
            status="running",
            started_at=datetime.now(timezone.utc),
            call_count=0,
            usage={"model_calls": 0},
        )
        self.session.add(run)
        self.session.flush()
        role_outputs = []
        output_types = (ImpactAssessment, ImpactAssessment, CandidateReview)
        try:
            tool_started = datetime.now(timezone.utc)
            tools.deterministic_facts()
            self.session.add(
                ToolInvocation(
                    id=uuid4().hex,
                    workflow_run_id=run.id,
                    tool_name="deterministic_facts",
                    status="completed",
                    started_at=tool_started,
                    finished_at=datetime.now(timezone.utc),
                    evidence_ids=list(context.evidence_ids),
                )
            )
            emit(type="tool_completed", tool_name="deterministic_facts", candidate_count=len(candidates))
            prompt = json.dumps(
                {
                    "event": context.model_dump(),
                    "candidate_ids": [candidate.id for candidate in candidates],
                    "instruction": "Return only the requested structured output.",
                },
                sort_keys=True,
            )
            for configuration, output_type in zip(APPROVED_AGENTS, output_types):
                self.reserve_call(run)
                started = datetime.now(timezone.utc)
                agent_run = AgentRun(
                    id=uuid4().hex,
                    workflow_run_id=run.id,
                    role=configuration.role,
                    model=configuration.model,
                    reasoning=configuration.reasoning,
                    status="running",
                    started_at=started,
                )
                self.session.add(agent_run)
                self.session.flush()
                emit(type="agent_started", role=configuration.role, model=configuration.model, reasoning=configuration.reasoning)
                try:
                    role_model = model_for_role(configuration.model) if model_for_role is not None else model
                    agent = build_agent(
                        configuration,
                        model_override=role_model,
                        output_type=output_type,
                    )
                    result = await Runner.run(
                        agent,
                        prompt,
                        max_turns=1,
                        run_config=RunConfig(
                            tracing_disabled=True,
                            workflow_name="AERIS Phase 4 active verification",
                        ),
                    )
                    output = result.final_output
                    if not isinstance(output, output_type):
                        raise TypeError("Agents SDK returned an unexpected structured output")
                    role_outputs.append(output)
                    usage = getattr(
                        getattr(result, "context_wrapper", None),
                        "usage",
                        None,
                    )
                    agent_run.status = "completed"
                    agent_run.output = output.model_dump()
                    agent_run.finished_at = datetime.now(timezone.utc)
                    if usage is not None:
                        agent_run.input_tokens = usage.input_tokens
                        agent_run.output_tokens = usage.output_tokens
                    emit(
                        type="agent_completed",
                        role=configuration.role,
                        model=configuration.model,
                        input_tokens=agent_run.input_tokens,
                        output_tokens=agent_run.output_tokens,
                    )
                except Exception as exc:
                    agent_run.status = "failed"
                    agent_run.error = str(exc)
                    agent_run.finished_at = datetime.now(timezone.utc)
                    run.status = "failed"
                    run.error = str(exc)
                    run.finished_at = datetime.now(timezone.utc)
                    run.usage = {"model_calls": run.call_count}
                    self.session.commit()
                    emit(type="agent_failed", role=configuration.role, model=configuration.model, error=type(exc).__name__)
                    raise
            strategy = role_outputs[-1]
            valid_ids = {candidate.id for candidate in candidates if candidate.status == "eligible"}
            eligible = tuple(
                candidate_id
                for candidate_id in strategy.candidate_ids
                if candidate_id in valid_ids
            )
            recommendation = ConsolidatedRecommendation(
                eligible_candidate_ids=eligible,
                explanation=strategy.rationale,
                alternatives=tuple(strategy.candidate_ids),
                escalation_flags=tuple(strategy.missing_facts),
                execution_mode="active",
                executable=False,
            )
            run.status = "completed"
            run.finished_at = datetime.now(timezone.utc)
            run.usage = {
                "model_calls": run.call_count,
                "roles_completed": len(role_outputs),
                "input_tokens": sum(
                    agent.input_tokens or 0
                    for agent in self.session.scalars(
                        select(AgentRun).where(AgentRun.workflow_run_id == run.id)
                    )
                ),
                "output_tokens": sum(
                    agent.output_tokens or 0
                    for agent in self.session.scalars(
                        select(AgentRun).where(AgentRun.workflow_run_id == run.id)
                    )
                ),
            }
            self.session.commit()
            emit(
                type="workflow_completed",
                roles_completed=len(role_outputs),
                eligible_count=len(eligible),
            )
            return recommendation
        except Exception as exc:
            if run.status != "failed":
                run.status = "failed"
                run.finished_at = datetime.now(timezone.utc)
                self.session.commit()
            emit(type="workflow_failed", error=type(exc).__name__)
            raise
