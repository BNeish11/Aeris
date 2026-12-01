from dataclasses import dataclass


@dataclass(frozen=True)
class EnvironmentContext:
    environment: str
    scenario_id: str
    snapshot_id: str | None = None
    correlation_id: str | None = None
    actor: str = "system"

    def __post_init__(self) -> None:
        if self.environment not in {"live", "test"}:
            raise ValueError("environment must be 'live' or 'test'")
