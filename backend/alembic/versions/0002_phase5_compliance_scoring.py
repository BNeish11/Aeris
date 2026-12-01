from alembic import op
import sqlalchemy as sa


revision = "0002_phase5_compliance_scoring"
down_revision = "0001_phase1_operational_foundation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("rule_registry", sa.Column("source", sa.String(255), server_default="AERIS", nullable=False))
    op.add_column("rule_registry", sa.Column("category", sa.String(64), server_default="operational", nullable=False))
    op.add_column("rule_registry", sa.Column("effective_date", sa.String(32), server_default="", nullable=False))
    op.add_column("rule_registry", sa.Column("owner", sa.String(120), server_default="AERIS", nullable=False))
    op.add_column("rule_registry", sa.Column("required_facts", sa.JSON(), server_default="[]", nullable=False))
    op.add_column("rule_registry", sa.Column("verification_status", sa.String(24), server_default="verified", nullable=False))
    op.add_column("rule_evaluations", sa.Column("facts", sa.JSON(), server_default="{}", nullable=False))
    op.add_column("rule_evaluations", sa.Column("reasons", sa.JSON(), server_default="[]", nullable=False))
    op.add_column("rule_evaluations", sa.Column("remediation", sa.JSON(), server_default="[]", nullable=False))
    op.add_column("rule_evaluations", sa.Column("evidence", sa.JSON(), server_default="[]", nullable=False))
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
