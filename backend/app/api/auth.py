from __future__ import annotations

from dataclasses import dataclass


# Local simulation only: there is no sign-in. Write routes record this fixed actor
# in audit and decision records so the audit trail stays populated.
LOCAL_ACTOR = "local-demo"


@dataclass(frozen=True)
class Session:
    actor: str
    role: str


def require_session() -> Session:
    """Dependency kept for route signatures; returns the fixed local actor."""
    return Session(LOCAL_ACTOR, "LOCAL_SIMULATION")
