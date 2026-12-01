"""Phase 8 approval, simulated execution, and audit persistence."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0003_phase8_execution_audit"
down_revision = "0002_phase5_compliance_scoring"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = inspect(op.get_bind())
    for table, columns in {
        "recommendations": (
            sa.Column("environment", sa.String(8), nullable=True),
            sa.Column("event_id", sa.String(64), nullable=True),
            sa.Column("snapshot_id", sa.String(64), nullable=True),
            sa.Column("candidate_version", sa.Integer(), nullable=True),
            sa.Column("version", sa.Integer(), nullable=True),
            sa.Column("rationale", sa.Text(), nullable=True),
            sa.Column("details", sa.JSON(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        ),
        "decisions": (
            sa.Column("actor", sa.String(120), nullable=True),
            sa.Column("reason", sa.Text(), nullable=True),
            sa.Column("idempotency_key", sa.String(120), nullable=True),
            sa.Column("expected_version", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("details", sa.JSON(), nullable=True),
        ),
        "execution_tasks": (
            sa.Column("environment", sa.String(8), nullable=True),
            sa.Column("department", sa.String(64), nullable=True),
            sa.Column("dependencies", sa.JSON(), nullable=True),
            sa.Column("blockers", sa.JSON(), nullable=True),
            sa.Column("completion_evidence", sa.JSON(), nullable=True),
            sa.Column("progress", sa.Integer(), nullable=True),
            sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        ),
    }.items():
        existing = {column["name"] for column in inspector.get_columns(table)}
        for column in columns:
            if column.name not in existing:
                op.add_column(table, column)
    index_names = {index["name"] for index in inspector.get_indexes("decisions")}
    if "uq_decisions_idempotency_key" not in index_names:
        op.create_index(
            "uq_decisions_idempotency_key",
            "decisions",
            ["idempotency_key"],
            unique=True,
        )
    if not inspector.has_table("simulated_mutations"):
        op.create_table(
            "simulated_mutations",
            sa.Column("id", sa.String(64), primary_key=True),
            sa.Column("recommendation_id", sa.String(64), sa.ForeignKey("recommendations.id"), nullable=False),
            sa.Column("environment", sa.String(8), nullable=False),
            sa.Column("entity_type", sa.String(64), nullable=False),
            sa.Column("entity_id", sa.String(64), nullable=False),
            sa.Column("before", sa.JSON(), nullable=False),
            sa.Column("after", sa.JSON(), nullable=False),
            sa.Column("status", sa.String(24), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )


def downgrade() -> None:
    op.drop_table("simulated_mutations")
    op.drop_index("uq_decisions_idempotency_key", table_name="decisions")
    for table, names in {
        "execution_tasks": ("updated_at", "created_at", "due_at", "progress", "completion_evidence", "blockers", "dependencies", "department", "environment"),
        "decisions": ("details", "created_at", "expected_version", "idempotency_key", "reason", "actor"),
        "recommendations": ("updated_at", "created_at", "details", "rationale", "version", "candidate_version", "snapshot_id", "event_id", "environment"),
    }.items():
        for name in names:
            op.drop_column(table, name)
