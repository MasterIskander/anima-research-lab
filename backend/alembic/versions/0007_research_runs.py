"""add research runs and the workflow status

Revision ID: 0007_research_runs
Revises: 0006_event_causation_not_self
Create Date: 2026-12-18

No example runs are inserted.

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = "0007_research_runs"
down_revision: str | None = "0006_event_causation_not_self"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

research_run_status = postgresql.ENUM(
    "created",
    "plan_proposed",
    "plan_approved",
    "running",
    "critique",
    "synthesis",
    "review_required",
    "completed",
    "failed",
    "cancelled",
    "budget_exhausted",
    name="research_run_status",
    create_type=False,
)
event_actor_type = postgresql.ENUM(
    "human",
    "agent",
    "system",
    "external",
    name="event_actor_type",
    create_type=False,
)


def upgrade() -> None:
    postgresql.ENUM(
        "created",
        "plan_proposed",
        "plan_approved",
        "running",
        "critique",
        "synthesis",
        "review_required",
        "completed",
        "failed",
        "cancelled",
        "budget_exhausted",
        name="research_run_status",
    ).create(op.get_bind(), checkfirst=True)
    op.create_table(
        "research_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("question_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("objective", sa.Text(), nullable=False),
        sa.Column("status", research_run_status, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_type", event_actor_type, nullable=False),
        sa.Column("created_by_id", sa.String(length=200), nullable=True),
        sa.Column("correlation_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.Column("proposed_plan", postgresql.JSONB(), nullable=True),
        sa.Column("approved_plan", postgresql.JSONB(), nullable=True),
        sa.Column("result_summary", postgresql.JSONB(), nullable=True),
        sa.Column("execution_metadata", postgresql.JSONB(), nullable=True),
        sa.ForeignKeyConstraint(
            ["question_id"],
            ["research_questions.id"],
            name="fk_research_runs_question_id",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("length(title) > 0", name="ck_research_runs_title_not_empty"),
        sa.CheckConstraint("length(objective) > 0", name="ck_research_runs_objective_not_empty"),
        sa.CheckConstraint(
            "created_by_id IS NULL OR length(created_by_id) > 0",
            name="ck_research_runs_created_by_id_not_empty",
        ),
        sa.CheckConstraint(
            "failure_reason IS NULL OR length(failure_reason) > 0",
            name="ck_research_runs_failure_reason_not_empty",
        ),
        sa.CheckConstraint(
            "proposed_plan IS NULL OR jsonb_typeof(proposed_plan) = 'object'",
            name="ck_research_runs_proposed_plan_object",
        ),
        sa.CheckConstraint(
            "approved_plan IS NULL OR jsonb_typeof(approved_plan) = 'object'",
            name="ck_research_runs_approved_plan_object",
        ),
        sa.CheckConstraint(
            "result_summary IS NULL OR jsonb_typeof(result_summary) = 'object'",
            name="ck_research_runs_result_summary_object",
        ),
        sa.CheckConstraint(
            "execution_metadata IS NULL OR jsonb_typeof(execution_metadata) = 'object'",
            name="ck_research_runs_execution_metadata_object",
        ),
    )
    op.create_index("ix_research_runs_question_id", "research_runs", ["question_id"])
    op.create_index("ix_research_runs_status", "research_runs", ["status"])
    op.create_index("ix_research_runs_created_at", "research_runs", ["created_at"])
    op.create_index("ix_research_runs_correlation_id", "research_runs", ["correlation_id"])
    op.execute(
        """
        CREATE TRIGGER trg_research_runs_updated_at
        BEFORE UPDATE ON research_runs
        FOR EACH ROW
        EXECUTE FUNCTION anima_set_updated_at();
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_research_runs_updated_at ON research_runs")
    op.drop_index("ix_research_runs_correlation_id", table_name="research_runs")
    op.drop_index("ix_research_runs_created_at", table_name="research_runs")
    op.drop_index("ix_research_runs_status", table_name="research_runs")
    op.drop_index("ix_research_runs_question_id", table_name="research_runs")
    op.drop_table("research_runs")
    postgresql.ENUM(name="research_run_status").drop(op.get_bind(), checkfirst=True)
