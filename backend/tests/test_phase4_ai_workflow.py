import tempfile
import unittest
import json
from types import SimpleNamespace
from pathlib import Path

from agents import Model
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.agents.contracts import EventContext
from backend.app.agents.factory import APPROVED_AGENTS, build_agent
from backend.app.db.engines import create_engine_for
from backend.app.models import OperationalEvent, WorkflowRun
from backend.app.services.data_foundation import seed_environment
from backend.app.workflows.ai_controller import (
    AIWorkflowController,
    DuplicateWorkflowError,
    WorkflowLimitError,
)


class Phase4WorkflowTest(unittest.TestCase):
    class MockModel(Model):
        def __init__(self, *, fail_on: int | None = None):
            self.calls = 0
            self.fail_on = fail_on

        async def get_response(
            self,
            system_instructions,
            input,
            model_settings,
            tools,
            output_schema,
            handoffs,
            tracing,
            *,
            previous_response_id,
            conversation_id,
            prompt,
        ):
            from agents import ModelResponse
            from agents.items import ResponseOutputMessage, ResponseOutputText
            from agents.usage import Usage

            self.calls += 1
            if self.fail_on == self.calls:
                raise RuntimeError("mock model failure")
            payload = (
                {"affected_ids": [], "bottlenecks": [], "downstream_impacts": [],
                 "uncertainty": [], "evidence_ids": []}
                if self.calls < 3
                else {"candidate_ids": [], "tradeoffs": {}, "risks": [],
                      "rationale": "mock review", "missing_facts": []}
            )
            text = json.dumps(payload)
            output = ResponseOutputMessage(
                id=f"message-{self.calls}",
                content=[ResponseOutputText(
                    annotations=[], text=text, type="output_text"
                )],
                role="assistant",
                status="completed",
                type="message",
            )
            return ModelResponse(
                output=[output],
                usage=Usage(requests=1, input_tokens=10, output_tokens=5, total_tokens=15),
                response_id=f"response-{self.calls}",
            )

        async def stream_response(
            self,
            system_instructions,
            input,
            model_settings,
            tools,
            output_schema,
            handoffs,
            tracing,
            *,
            previous_response_id,
            conversation_id,
            prompt,
        ):
            if False:
                yield None

    def test_offline_controller_returns_structured_non_executable_output(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            snapshot_id = seed_environment("test", root=root, seed=20, days=1)
            engine = create_engine_for("test", root)
            with Session(engine) as session:
                session.add(
                    OperationalEvent(
                        id="event-1",
                        environment="test",
                        snapshot_id=snapshot_id,
                        status="monitoring",
                        event_version="1",
                        cause="flight-delay",
                        severity="medium",
                        affected_ids=["F00000"],
                        evidence={"source": "test"},
                    )
                )
                session.commit()
                context = EventContext(
                    mode="test",
                    event_id="event-1",
                    event_version="1",
                    snapshot_id=snapshot_id,
                    evidence_ids=("F00000",),
                )
                result = AIWorkflowController(session).run_offline(context)
                self.assertEqual(result.execution_mode, "offline")
                self.assertFalse(result.executable)
                self.assertEqual(result.eligible_candidate_ids, ())
                run = session.scalar(select(WorkflowRun))
                self.assertEqual(run.call_count, 0)
                self.assertEqual(run.status, "completed")
                with self.assertRaises(DuplicateWorkflowError):
                    AIWorkflowController(session).run_offline(context)
            engine.dispose()

    def test_context_rejects_cross_snapshot_event(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            snapshot_id = seed_environment("test", root=root, seed=21, days=1)
            engine = create_engine_for("test", root)
            with Session(engine) as session:
                session.add(
                    OperationalEvent(
                        id="event-2",
                        environment="test",
                        snapshot_id=snapshot_id,
                        status="monitoring",
                        event_version="1",
                    )
                )
                session.commit()
                with self.assertRaises(ValueError):
                    AIWorkflowController(session).run_offline(
                        EventContext(
                            mode="test",
                            event_id="event-2",
                            event_version="1",
                            snapshot_id="wrong-snapshot",
                        )
                    )
            engine.dispose()

    def test_approved_agents_construct_without_network_calls(self) -> None:
        agents = [build_agent(configuration) for configuration in APPROVED_AGENTS]
        self.assertEqual([agent.model for agent in agents], [
            "gpt-6.1-terra",
            "gpt-6-luna",
            "gpt-6.2-sol",
        ])

    def test_workflow_call_limit_is_bounded(self) -> None:
        controller = AIWorkflowController.__new__(AIWorkflowController)
        controller.max_calls = 2
        run = SimpleNamespace(call_count=1)
        controller.reserve_call(run)
        self.assertEqual(run.call_count, 2)
        with self.assertRaises(WorkflowLimitError):
            controller.reserve_call(run)

    def test_active_workflow_uses_three_attempts_and_persists_telemetry(self) -> None:
        import asyncio
        from backend.app.models import AgentRun
        from backend.app.workflows.ai_controller import AIWorkflowController

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            snapshot_id = seed_environment("test", root=root, seed=22, days=1)
            engine = create_engine_for("test", root)
            with Session(engine) as session:
                session.add(
                    OperationalEvent(
                        id="event-active",
                        environment="test",
                        snapshot_id=snapshot_id,
                        status="monitoring",
                        event_version="1",
                    )
                )
                session.commit()
                context = EventContext(
                    mode="test",
                    event_id="event-active",
                    event_version="1",
                    snapshot_id=snapshot_id,
                )
                model = self.MockModel()
                result = asyncio.run(
                    AIWorkflowController(session).run_active(context, model=model)
                )
                self.assertEqual(result.execution_mode, "active")
                self.assertFalse(result.executable)
                run = session.scalar(select(WorkflowRun))
                self.assertEqual(run.call_count, 3)
                self.assertEqual(run.usage["model_calls"], 3)
                self.assertEqual(run.usage["input_tokens"], 30)
                self.assertEqual(run.usage["output_tokens"], 15)
                self.assertEqual(
                    len(session.scalars(
                        select(AgentRun).where(AgentRun.workflow_run_id == run.id)
                    ).all()),
                    3,
                )
                self.assertEqual(model.calls, 3)
            engine.dispose()

    def test_failed_attempt_counts_against_limit_and_telemetry(self) -> None:
        import asyncio
        from backend.app.models import AgentRun
        from backend.app.workflows.ai_controller import AIWorkflowController

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            snapshot_id = seed_environment("test", root=root, seed=23, days=1)
            engine = create_engine_for("test", root)
            with Session(engine) as session:
                session.add(
                    OperationalEvent(
                        id="event-fail",
                        environment="test",
                        snapshot_id=snapshot_id,
                        status="monitoring",
                        event_version="1",
                    )
                )
                session.commit()
                context = EventContext(
                    mode="test",
                    event_id="event-fail",
                    event_version="1",
                    snapshot_id=snapshot_id,
                )
                model = self.MockModel(fail_on=2)
                with self.assertRaises(RuntimeError):
                    asyncio.run(
                        AIWorkflowController(session).run_active(context, model=model)
                    )
                run = session.scalar(select(WorkflowRun))
                self.assertEqual(run.call_count, 2)
                self.assertEqual(run.status, "failed")
                self.assertEqual(model.calls, 2)
                statuses = session.scalars(
                    select(AgentRun.status).where(AgentRun.workflow_run_id == run.id)
                ).all()
                self.assertEqual(statuses, ["completed", "failed"])
            engine.dispose()

    def test_active_workflow_emits_metadata_steps_and_per_role_models(self) -> None:
        import asyncio
        from backend.app.workflows.ai_controller import AIWorkflowController

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            snapshot_id = seed_environment("test", root=root, seed=24, days=1)
            engine = create_engine_for("test", root)
            with Session(engine) as session:
                session.add(
                    OperationalEvent(
                        id="event-steps",
                        environment="test",
                        snapshot_id=snapshot_id,
                        status="monitoring",
                        event_version="1",
                    )
                )
                session.commit()
                context = EventContext(
                    mode="test",
                    event_id="event-steps",
                    event_version="1",
                    snapshot_id=snapshot_id,
                )
                model = self.MockModel()
                requested_models: list[str] = []
                steps: list[dict] = []

                def model_for_role(name: str):
                    requested_models.append(name)
                    return model

                asyncio.run(
                    AIWorkflowController(session).run_active(
                        context,
                        model_for_role=model_for_role,
                        on_step=steps.append,
                    )
                )
                self.assertEqual(
                    requested_models,
                    ["gpt-6.1-terra", "gpt-6-luna", "gpt-6.2-sol"],
                )
                types = [step["type"] for step in steps]
                self.assertEqual(
                    types,
                    [
                        "tool_completed",
                        "agent_started", "agent_completed",
                        "agent_started", "agent_completed",
                        "agent_started", "agent_completed",
                        "workflow_completed",
                    ],
                )
                for step in steps:
                    self.assertFalse(
                        {"reasoning_text", "rationale", "output"} & step.keys()
                    )
            engine.dispose()


if __name__ == "__main__":
    unittest.main()
