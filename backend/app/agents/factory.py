from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AgentConfiguration:
    role: str
    model: str
    reasoning: str


APPROVED_AGENTS = (
    AgentConfiguration("orchestrator", "gpt-6.1-terra", "medium"),
    AgentConfiguration("disruption_intelligence", "gpt-6-luna", "low"),
    AgentConfiguration("recovery_strategy", "gpt-6.2-sol", "medium"),
)


def build_agent(configuration: AgentConfiguration, *, model_override=None, output_type=None):
    """Build an Agents SDK agent without making a request."""
    from agents import Agent, AgentOutputSchema, ModelSettings
    from agents.model_settings import Reasoning

    return Agent(
        name=configuration.role,
        instructions=(
            "Use only verified evidence and supplied deterministic candidates. "
            "Do not invent data, bypass gates, or execute actions."
        ),
        model=model_override or configuration.model,
        model_settings=ModelSettings(
            reasoning=Reasoning(effort=configuration.reasoning),
            max_tokens=500,
        ),
        output_type=(
            AgentOutputSchema(output_type, strict_json_schema=False)
            if output_type is not None
            else None
        ),
    )
