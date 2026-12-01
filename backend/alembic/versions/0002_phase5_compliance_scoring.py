from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = "0002_phase5_compliance_scoring"
down_revision = "0001_phase1_operational_foundation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = inspect(op.get_bind())
    for table, columns in {
        "rule_registry": (
            ("source", sa.String(255), "AERIS"),
            ("category", sa.String(64), "operational"),
            ("effective_date", sa.String(32), ""),
            ("owner", sa.String(120), "AERIS"),
            ("required_facts", sa.JSON(), "[]"),
            ("verification_status", sa.String(24), "verified"),
        ),
        "rule_evaluations": (
            ("facts", sa.JSON(), "{}"),
            ("reasons", sa.JSON(), "[]"),
            ("remediation", sa.JSON(), "[]"),
            ("evidence", sa.JSON(), "[]"),
        ),
    }.items():
        existing = {column["name"] for column in inspector.get_columns(table)}
        for name, column_type, default in columns:
            if name not in existing:
                op.add_column(
                    table,
                    sa.Column(name, column_type, server_default=default, nullable=False),
                )
    if not inspector.has_table("operational_health_scores"):
        op.create_table(
            "operational_health_scores",
            sa.Column("id", sa.String(64), primary_key=True),
            sa.Column("environment", sa.String(8), nullable=False),
            sa.Column("snapshot_id", sa.String(64), sa.ForeignKey("state_snapshots.id"), nullable=False),
            sa.Column("measurement_window", sa.String(120), nullable=False),
            sa.Column("status", sa.String(24), nullable=False),
            sa.Column("overall_score", sa.Numeric(6, 2)),
            sa.Column("areas", sa.JSON(), nullable=False),
            sa.Column("formula_version", sa.String(32), nullable=False),
            sa.Column("previous_score", sa.Numeric(6, 2)),
            sa.Column("trend", sa.String(16), nullable=False),
            sa.Column("complete", sa.Boolean(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )


def downgrade() -> None:
    op.drop_table("operational_health_scores")
    for table, column in (
        ("rule_evaluations", "evidence"), ("rule_evaluations", "remediation"),
        ("rule_evaluations", "reasons"), ("rule_evaluations", "facts"),
        ("rule_registry", "verification_status"), ("rule_registry", "required_facts"),
        ("rule_registry", "owner"), ("rule_registry", "effective_date"),
        ("rule_registry", "category"), ("rule_registry", "source"),
    ):
        op.drop_column(table, column)
