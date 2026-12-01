"""Independent Phase 5 compliance, recovery scoring, and health calculations."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
from typing import Mapping, Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import (
    CandidatePlan,
    OperationalHealthScore,
    RuleEvaluation,
    RuleRegistry,
)


RULE_VERSION = "phase5-1"
SCORE_VERSION = "phase5-score-1"
HEALTH_VERSION = "phase5-health-1"
WEIGHTS = {"N": Decimal("0.25"), "P": Decimal("0.25"), "R": Decimal("0.20"),
           "C": Decimal("0.15"), "T": Decimal("0.15")}


@dataclass(frozen=True)
class RuleDefinition:
    id: str
    category: str
    required_facts: tuple[str, ...]
    source: str = "AERIS educational rule set"
    owner: str = "AERIS"


@dataclass(frozen=True)
class RuleResult:
    outcome: str
    reasons: tuple[str, ...] = ()
    remediation: tuple[str, ...] = ()
    evidence: tuple[str, ...] = ()


@dataclass(frozen=True)
class ComplianceResult:
    outcome: str
    evaluations: tuple[RuleResult, ...]


@dataclass(frozen=True)
class ScoreResult:
    score: Decimal
    dimensions: Mapping[str, Decimal]
    raw: Mapping[str, Decimal]


@dataclass(frozen=True)
class HealthResult:
    score: Decimal | None
    status: str
    areas: Mapping[str, Mapping[str, object]]
    complete: bool


DEFAULT_RULES = (
    RuleDefinition("aircraft-operational", "aircraft_maintenance", ("aircraft_ready",)),
    RuleDefinition("crew-qualified", "crew_duty_rest", ("crew_eligible",)),
    RuleDefinition("airport-operating", "airport_airspace", ("airport_permitted",)),
    RuleDefinition("passenger-obligations", "passenger", ("passengers_accommodated",)),
    RuleDefinition("resources-available", "resources", ("resources_fulfilled",)),
    RuleDefinition("approval-limit", "approval_limits", ("approval_within_limit",)),
)


def register_rules(session: Session, rules: Sequence[RuleDefinition] = DEFAULT_RULES) -> None:
    for rule in rules:
        if session.get(RuleRegistry, rule.id):
            continue
        session.add(RuleRegistry(
            id=rule.id, version=RULE_VERSION, status="active", source=rule.source,
            category=rule.category, effective_date="phase5", owner=rule.owner,
            required_facts=list(rule.required_facts), verification_status="verified",
        ))


def _rule_result(rule: RuleDefinition, facts: Mapping[str, object]) -> RuleResult:
    missing = [key for key in rule.required_facts if key not in facts or facts[key] is None]
    if missing:
        return RuleResult("Review", tuple(f"missing-fact:{key}" for key in missing),
                           ("verify-required-operational-facts",))
    failures = [key for key in rule.required_facts if facts[key] is False]
    if failures:
        return RuleResult("Block", tuple(f"mandatory-failure:{key}" for key in failures),
                           ("resolve-mandatory-operational-failure",))
    return RuleResult("Pass")


def evaluate_candidate(
    session: Session,
    candidate: CandidatePlan,
    *,
    facts: Mapping[str, object],
    rules: Sequence[RuleDefinition] = DEFAULT_RULES,
    evidence: Sequence[str] = (),
) -> ComplianceResult:
    register_rules(session, rules)
    results = []
    for rule in rules:
        result = _rule_result(rule, facts)
        results.append(result)
        evaluation_id = sha256(f"{candidate.id}:{rule.id}:{RULE_VERSION}".encode()).hexdigest()[:64]
        existing = session.get(RuleEvaluation, evaluation_id)
        if existing:
            existing.outcome = result.outcome
            existing.facts = dict(facts)
            existing.reasons = list(result.reasons)
            existing.remediation = list(result.remediation)
            existing.evidence = list(evidence)
        else:
            session.add(RuleEvaluation(
                id=evaluation_id, rule_id=rule.id, candidate_plan_id=candidate.id,
                outcome=result.outcome, facts=dict(facts), reasons=list(result.reasons),
                remediation=list(result.remediation), evidence=list(evidence),
            ))
    outcome = "Block" if any(item.outcome == "Block" for item in results) else (
        "Review" if any(item.outcome == "Review" for item in results) else "Pass"
    )
    candidate.details = {**candidate.details, "compliance_outcome": outcome,
                        "rule_version": RULE_VERSION}
    candidate.status = "eligible" if outcome == "Pass" else outcome.lower()
    return ComplianceResult(outcome, tuple(results))


def _bounded(value: Decimal) -> Decimal:
    return max(Decimal("0"), min(Decimal("100"), value))


def _percentage(numerator: Decimal, denominator: Decimal) -> Decimal:
    return Decimal("100") if denominator == 0 else _bounded(numerator / denominator * 100)


def score_candidate(
    *,
    raw: Mapping[str, Decimal | int | float],
    cost_benchmark: Decimal,
    time_benchmark: Decimal,
) -> ScoreResult:
    """Score one eligible candidate; raw values use approved higher-is-better semantics."""
    values = {key: Decimal(str(value)) for key, value in raw.items()}
    network = _percentage(values.get("restored_flights", 0) + values.get("protected_downstream", 0),
                          values.get("network_denominator", 0))
    passenger = _percentage(values.get("accommodated_passengers", 0),
                            values.get("affected_passengers", 0))
    resources = _percentage(values.get("fulfilled_resource_units", 0),
                            values.get("required_resource_units", 0))
    cost = _bounded(Decimal("100") * (Decimal("2") - values.get("cost", 0) / cost_benchmark)) if cost_benchmark else Decimal("0")
    duration = _bounded(Decimal("100") * (Decimal("2") - values.get("duration", 0) / time_benchmark)) if time_benchmark else Decimal("0")
    dimensions = {"N": network, "P": passenger, "R": resources, "C": cost, "T": duration}
    score = _bounded(sum((dimensions[key] * weight for key, weight in WEIGHTS.items()), Decimal("0")))
    return ScoreResult(score, dimensions, values)


def rank_eligible(candidates: Sequence[tuple[CandidatePlan, ScoreResult]]) -> list[tuple[CandidatePlan, ScoreResult]]:
    """Return only independently eligible candidates in stable score order."""
    eligible = [
        item for item in candidates
        if item[0].status == "eligible"
        and item[0].details.get("compliance_outcome") == "Pass"
    ]
    return sorted(eligible, key=lambda item: (-item[1].score, item[0].id))


def persist_candidate_score(candidate: CandidatePlan, result: ScoreResult) -> None:
    """Persist the auditable score breakdown without making the plan executable."""
    candidate.details = {
        **candidate.details,
        "score_version": SCORE_VERSION,
        "score": str(result.score),
        "dimensions": {key: str(value) for key, value in result.dimensions.items()},
        "raw_measurements": {key: str(value) for key, value in result.raw.items()},
        "weights": {key: str(value) for key, value in WEIGHTS.items()},
    }


def calculate_health(areas: Mapping[str, tuple[int, int, bool]]) -> HealthResult:
    values: dict[str, dict[str, object]] = {}
    unknown = False
    for name, (numerator, denominator, verified) in areas.items():
        if denominator < 0 or numerator < 0 or numerator > denominator or not verified:
            unknown = True
            values[name] = {"numerator": numerator, "denominator": denominator, "score": None}
        else:
            values[name] = {"numerator": numerator, "denominator": denominator,
                            "score": float(_percentage(Decimal(numerator), Decimal(denominator)))}
    if unknown or len(values) != 6:
        return HealthResult(None, "Incomplete", values, False)
    score = _bounded(sum((Decimal(str(item["score"])) for item in values.values()), Decimal("0")) / 6)
    status = "Healthy" if score >= 85 else "Degraded" if score >= 60 else "Critical"
    return HealthResult(score, status, values, True)


def persist_health(
    session: Session,
    *,
    environment: str,
    snapshot_id: str,
    measurement_window: str,
    result: HealthResult,
    previous_score: Decimal | None = None,
) -> OperationalHealthScore:
    trend = "unchanged" if previous_score is None or result.score is None else (
        "up" if result.score > previous_score else "down" if result.score < previous_score else "unchanged"
    )
    row = OperationalHealthScore(
        id=sha256(f"{environment}:{snapshot_id}:{measurement_window}:{HEALTH_VERSION}".encode()).hexdigest()[:64],
        environment=environment, snapshot_id=snapshot_id, measurement_window=measurement_window,
        status=result.status, overall_score=result.score, areas=dict(result.areas),
        formula_version=HEALTH_VERSION, previous_score=previous_score, trend=trend,
        complete=result.complete, created_at=datetime.now(timezone.utc),
    )
    session.merge(row)
    return row
