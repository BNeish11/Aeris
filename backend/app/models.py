from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class SourceRegistry(Base):
    __tablename__ = "source_registry"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), unique=True)
    source_kind: Mapped[str] = mapped_column(String(40))
    provenance_class: Mapped[str] = mapped_column(String(40))
    file_hash: Mapped[str | None] = mapped_column(String(64))
    scenario_date: Mapped[str | None] = mapped_column(String(20))
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)


class IngestionRecord(Base):
    __tablename__ = "ingestion_records"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    environment: Mapped[str] = mapped_column(String(8))
    source_name: Mapped[str] = mapped_column(String(80))
    source_record_id: Mapped[str] = mapped_column(String(160))
    source_version: Mapped[str] = mapped_column(String(80))
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    valid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    freshness_status: Mapped[str] = mapped_column(String(24))
    status: Mapped[str] = mapped_column(String(24))
    content_hash: Mapped[str] = mapped_column(String(64))
    raw_payload: Mapped[dict] = mapped_column(JSON)
    quality: Mapped[dict] = mapped_column(JSON, default=dict)
    __table_args__ = (
        UniqueConstraint(
            "environment",
            "source_name",
            "source_record_id",
            "source_version",
        ),
    )


class SourceHealth(Base):
    __tablename__ = "source_health"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    environment: Mapped[str] = mapped_column(String(8))
    source_name: Mapped[str] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(24))
    last_observed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    freshness_deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class MonitoringJob(Base):
    __tablename__ = "monitoring_jobs"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    environment: Mapped[str] = mapped_column(String(8))
    source_name: Mapped[str] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(24))
    interval_seconds: Mapped[int] = mapped_column(Integer)
    last_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)


class ImportBatch(Base):
    __tablename__ = "import_batches"
    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("source_registry.id"))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20))


class StagedWorkbookRow(Base):
    __tablename__ = "staged_workbook_rows"
    id: Mapped[int] = mapped_column(primary_key=True)
    batch_id: Mapped[int] = mapped_column(ForeignKey("import_batches.id"))
    sheet_name: Mapped[str] = mapped_column(String(120))
    row_number: Mapped[int] = mapped_column(Integer)
    raw_values: Mapped[dict] = mapped_column(JSON)
    row_status: Mapped[str] = mapped_column(String(20), default="staged")
    reason: Mapped[str | None] = mapped_column(Text)
    __table_args__ = (
        UniqueConstraint("batch_id", "sheet_name", "row_number"),
    )


class Airport(Base):
    __tablename__ = "airports"
    id: Mapped[str] = mapped_column(String(8), primary_key=True)
    original_code: Mapped[str | None] = mapped_column(String(8))
    name: Mapped[str] = mapped_column(String(120))
    timezone: Mapped[str] = mapped_column(String(64))
    source_id: Mapped[int | None] = mapped_column(ForeignKey("source_registry.id"))


class Aircraft(Base):
    __tablename__ = "aircraft"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    aircraft_type: Mapped[str] = mapped_column(String(32))
    source_id: Mapped[int | None] = mapped_column(ForeignKey("source_registry.id"))
    provenance_class: Mapped[str] = mapped_column(String(40))


class Flight(Base):
    __tablename__ = "flights"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    origin: Mapped[str] = mapped_column(ForeignKey("airports.id"))
    destination: Mapped[str] = mapped_column(ForeignKey("airports.id"))
    aircraft_id: Mapped[str | None] = mapped_column(ForeignKey("aircraft.id"))
    departure_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    arrival_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    capacity: Mapped[int] = mapped_column(Integer, default=175)
    status: Mapped[str] = mapped_column(String(24), default="scheduled")
    provenance_class: Mapped[str] = mapped_column(String(40))


class CrewMember(Base):
    __tablename__ = "crew_members"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    role: Mapped[str] = mapped_column(String(24))
    base_airport: Mapped[str] = mapped_column(ForeignKey("airports.id"))
    duty_hours_remaining: Mapped[Decimal] = mapped_column(Numeric(6, 2))
    source_id: Mapped[int | None] = mapped_column(ForeignKey("source_registry.id"))
    provenance_class: Mapped[str] = mapped_column(String(40))
    __table_args__ = (
        CheckConstraint("duty_hours_remaining >= 0", name="ck_crew_duty_nonnegative"),
    )


class PassengerGroup(Base):
    __tablename__ = "passenger_groups"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    flight_id: Mapped[str] = mapped_column(ForeignKey("flights.id"))
    itinerary_id: Mapped[str | None] = mapped_column(ForeignKey("itineraries.id"))
    passenger_count: Mapped[int] = mapped_column(Integer)
    connecting_count: Mapped[int] = mapped_column(Integer, default=0)
    provenance_class: Mapped[str] = mapped_column(String(40))
    __table_args__ = (
        CheckConstraint("passenger_count >= 0", name="ck_passengers_nonnegative"),
        CheckConstraint("connecting_count >= 0", name="ck_connecting_nonnegative"),
    )


class RecoveryResource(Base):
    __tablename__ = "recovery_resources"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    resource_type: Mapped[str] = mapped_column(String(32))
    name: Mapped[str] = mapped_column(String(120))
    location: Mapped[str | None] = mapped_column(ForeignKey("airports.id"))
    capacity: Mapped[int] = mapped_column(Integer)
    available: Mapped[int] = mapped_column(Integer)
    provenance_class: Mapped[str] = mapped_column(String(40))
    __table_args__ = (
        CheckConstraint("capacity >= 0", name="ck_resource_capacity_nonnegative"),
        CheckConstraint("available >= 0", name="ck_resource_available_nonnegative"),
        CheckConstraint("available <= capacity", name="ck_resource_available_bounded"),
    )


class StateSnapshot(Base):
    __tablename__ = "state_snapshots"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    environment: Mapped[str] = mapped_column(String(8))
    scenario_id: Mapped[str] = mapped_column(String(64))
    seed: Mapped[int | None] = mapped_column(Integer)
    generator_version: Mapped[str | None] = mapped_column(String(40))
    validation_status: Mapped[str] = mapped_column(String(24))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    counts: Mapped[dict] = mapped_column(JSON, default=dict)


class OperationalMode(Base):
    __tablename__ = "operational_modes"
    id: Mapped[str] = mapped_column(String(16), primary_key=True)
    description: Mapped[str] = mapped_column(String(120))


class FlightSnapshot(Base):
    __tablename__ = "flight_snapshots"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    flight_id: Mapped[str] = mapped_column(ForeignKey("flights.id"))
    snapshot_id: Mapped[str] = mapped_column(ForeignKey("state_snapshots.id"))
    status: Mapped[str] = mapped_column(String(24))
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class AircraftSnapshot(Base):
    __tablename__ = "aircraft_snapshots"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    aircraft_id: Mapped[str] = mapped_column(ForeignKey("aircraft.id"))
    snapshot_id: Mapped[str] = mapped_column(ForeignKey("state_snapshots.id"))
    location: Mapped[str] = mapped_column(ForeignKey("airports.id"))
    available: Mapped[bool] = mapped_column(Boolean, default=True)


class CrewAvailability(Base):
    __tablename__ = "crew_availability"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    crew_member_id: Mapped[str] = mapped_column(ForeignKey("crew_members.id"))
    snapshot_id: Mapped[str] = mapped_column(ForeignKey("state_snapshots.id"))
    available: Mapped[bool] = mapped_column(Boolean, default=True)


class Itinerary(Base):
    __tablename__ = "itineraries"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    snapshot_id: Mapped[str] = mapped_column(ForeignKey("state_snapshots.id"))
    provenance_class: Mapped[str] = mapped_column(String(40))


class ItinerarySegment(Base):
    __tablename__ = "itinerary_segments"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    itinerary_id: Mapped[str] = mapped_column(ForeignKey("itineraries.id"))
    flight_id: Mapped[str] = mapped_column(ForeignKey("flights.id"))
    segment_order: Mapped[int] = mapped_column(Integer)


class FlightCrewAssignment(Base):
    __tablename__ = "flight_crew_assignments"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    flight_id: Mapped[str] = mapped_column(ForeignKey("flights.id"))
    crew_member_id: Mapped[str] = mapped_column(ForeignKey("crew_members.id"))
    assignment_role: Mapped[str] = mapped_column(String(24))
    __table_args__ = (
        UniqueConstraint("flight_id", "crew_member_id"),
    )


class AirportCondition(Base):
    __tablename__ = "airport_conditions"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    airport_id: Mapped[str] = mapped_column(ForeignKey("airports.id"))
    snapshot_id: Mapped[str] = mapped_column(ForeignKey("state_snapshots.id"))
    condition: Mapped[str] = mapped_column(String(64))


class WeatherObservation(Base):
    __tablename__ = "weather_observations"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    airport_id: Mapped[str] = mapped_column(ForeignKey("airports.id"))
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    provenance_class: Mapped[str] = mapped_column(String(40))


class WeatherAdvisory(Base):
    __tablename__ = "weather_advisories"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    airport_id: Mapped[str] = mapped_column(ForeignKey("airports.id"))
    valid_from: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    valid_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    advisory: Mapped[str] = mapped_column(Text)


class OperationalEvent(Base):
    __tablename__ = "operational_events"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    environment: Mapped[str] = mapped_column(String(8))
    snapshot_id: Mapped[str] = mapped_column(ForeignKey("state_snapshots.id"))
    status: Mapped[str] = mapped_column(String(24))
    event_version: Mapped[str] = mapped_column(String(80), default="1")
    cause: Mapped[str] = mapped_column(String(80), default="unknown")
    severity: Mapped[str] = mapped_column(String(24), default="monitoring")
    detected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    affected_ids: Mapped[list] = mapped_column(JSON, default=list)
    evidence: Mapped[dict] = mapped_column(JSON, default=dict)


class AnalysisRun(Base):
    __tablename__ = "analysis_runs"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    environment: Mapped[str] = mapped_column(String(8))
    snapshot_id: Mapped[str] = mapped_column(ForeignKey("state_snapshots.id"))
    status: Mapped[str] = mapped_column(String(24))


class CandidatePlan(Base):
    __tablename__ = "candidate_plans"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    analysis_run_id: Mapped[str] = mapped_column(ForeignKey("analysis_runs.id"))
    status: Mapped[str] = mapped_column(String(24))
    details: Mapped[dict] = mapped_column(JSON, default=dict)


class RuleRegistry(Base):
    __tablename__ = "rule_registry"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    version: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(24))
    source: Mapped[str] = mapped_column(String(255), default="AERIS")
    category: Mapped[str] = mapped_column(String(64), default="operational")
    effective_date: Mapped[str] = mapped_column(String(32), default="")
    owner: Mapped[str] = mapped_column(String(120), default="AERIS")
    required_facts: Mapped[list] = mapped_column(JSON, default=list)
    verification_status: Mapped[str] = mapped_column(String(24), default="verified")


class RuleEvaluation(Base):
    __tablename__ = "rule_evaluations"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    rule_id: Mapped[str] = mapped_column(ForeignKey("rule_registry.id"))
    candidate_plan_id: Mapped[str] = mapped_column(ForeignKey("candidate_plans.id"))
    outcome: Mapped[str] = mapped_column(String(24))
    facts: Mapped[dict] = mapped_column(JSON, default=dict)
    reasons: Mapped[list] = mapped_column(JSON, default=list)
    remediation: Mapped[list] = mapped_column(JSON, default=list)
    evidence: Mapped[list] = mapped_column(JSON, default=list)


class OperationalHealthScore(Base):
    __tablename__ = "operational_health_scores"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    environment: Mapped[str] = mapped_column(String(8))
    snapshot_id: Mapped[str] = mapped_column(ForeignKey("state_snapshots.id"))
    measurement_window: Mapped[str] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(24))
    overall_score: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    areas: Mapped[dict] = mapped_column(JSON, default=dict)
    formula_version: Mapped[str] = mapped_column(String(32))
    previous_score: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    trend: Mapped[str] = mapped_column(String(16), default="unchanged")
    complete: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Recommendation(Base):
    __tablename__ = "recommendations"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    candidate_plan_id: Mapped[str] = mapped_column(ForeignKey("candidate_plans.id"))
    status: Mapped[str] = mapped_column(String(24))
    environment: Mapped[str] = mapped_column(String(8), default="test")
    event_id: Mapped[str | None] = mapped_column(String(64))
    snapshot_id: Mapped[str | None] = mapped_column(String(64))
    candidate_version: Mapped[int] = mapped_column(Integer, default=1)
    version: Mapped[int] = mapped_column(Integer, default=1)
    rationale: Mapped[str] = mapped_column(Text, default="")
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Decision(Base):
    __tablename__ = "decisions"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    recommendation_id: Mapped[str] = mapped_column(ForeignKey("recommendations.id"))
    outcome: Mapped[str] = mapped_column(String(24))
    actor: Mapped[str] = mapped_column(String(120), default="coo")
    reason: Mapped[str] = mapped_column(Text, default="")
    idempotency_key: Mapped[str] = mapped_column(String(120), unique=True)
    expected_version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    details: Mapped[dict] = mapped_column(JSON, default=dict)


class ExecutionTask(Base):
    __tablename__ = "execution_tasks"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    recommendation_id: Mapped[str] = mapped_column(ForeignKey("recommendations.id"))
    status: Mapped[str] = mapped_column(String(24))
    environment: Mapped[str] = mapped_column(String(8), default="test")
    department: Mapped[str] = mapped_column(String(64), default="operations")
    dependencies: Mapped[list] = mapped_column(JSON, default=list)
    blockers: Mapped[list] = mapped_column(JSON, default=list)
    completion_evidence: Mapped[list] = mapped_column(JSON, default=list)
    progress: Mapped[int] = mapped_column(Integer, default=0)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class SimulatedMutation(Base):
    __tablename__ = "simulated_mutations"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    recommendation_id: Mapped[str] = mapped_column(ForeignKey("recommendations.id"))
    environment: Mapped[str] = mapped_column(String(8))
    entity_type: Mapped[str] = mapped_column(String(64))
    entity_id: Mapped[str] = mapped_column(String(64))
    before: Mapped[dict] = mapped_column(JSON, default=dict)
    after: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(24))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class AuditEvent(Base):
    __tablename__ = "audit_events"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    environment: Mapped[str] = mapped_column(String(8))
    action: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    details: Mapped[dict] = mapped_column(JSON, default=dict)


class WorkflowRun(Base):
    __tablename__ = "workflow_runs"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    environment: Mapped[str] = mapped_column(String(8))
    event_id: Mapped[str] = mapped_column(String(64))
    event_version: Mapped[str] = mapped_column(String(80))
    snapshot_id: Mapped[str] = mapped_column(ForeignKey("state_snapshots.id"))
    execution_mode: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(24))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    call_count: Mapped[int] = mapped_column(Integer, default=0)
    usage: Mapped[dict] = mapped_column(JSON, default=dict)
    error: Mapped[str | None] = mapped_column(Text)


class AgentRun(Base):
    __tablename__ = "agent_runs"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    workflow_run_id: Mapped[str] = mapped_column(ForeignKey("workflow_runs.id"))
    role: Mapped[str] = mapped_column(String(40))
    model: Mapped[str] = mapped_column(String(80))
    reasoning: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(24))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    input_tokens: Mapped[int | None] = mapped_column(Integer)
    output_tokens: Mapped[int | None] = mapped_column(Integer)
    error: Mapped[str | None] = mapped_column(Text)
    output: Mapped[dict] = mapped_column(JSON, default=dict)


class ToolInvocation(Base):
    __tablename__ = "tool_invocations"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    workflow_run_id: Mapped[str] = mapped_column(ForeignKey("workflow_runs.id"))
    tool_name: Mapped[str] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(24))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error: Mapped[str | None] = mapped_column(Text)
    evidence_ids: Mapped[list] = mapped_column(JSON, default=list)
