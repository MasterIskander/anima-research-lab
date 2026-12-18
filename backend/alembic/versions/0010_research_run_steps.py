"""add research run execution steps

Revision ID: 0010_research_run_steps
Revises: 0009_agent_model_profiles
Create Date: 2026-12-18

Does not seed steps, runs, or events.

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = "0010_research_run_steps"
down_revision: str | None = "0009_agent_model_profiles"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "research_run_steps",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("phase", sa.String(length=40), nullable=False),
        sa.Column("role_key", sa.String(length=80), nullable=False),
        sa.Column("agent_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role_version", sa.Integer(), nullable=False),
        sa.Column("model_profile_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("model_profile_version", sa.Integer(), nullable=False),
        sa.Column("provider_key", sa.String(length=80), nullable=False),
        sa.Column("model_key", sa.String(length=120), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("input_payload", postgresql.JSONB(), nullable=False),
        sa.Column("output_payload", postgresql.JSONB(), nullable=True),
        sa.Column("output_schema_version", sa.Integer(), nullable=True),
        sa.Column("execution_metadata", postgresql.JSONB(), nullable=False),
        sa.Column("error_code", sa.String(length=80), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["run_id"],
            ["research_runs.id"],
            name="fk_research_run_steps_run_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["agent_id"],
            ["agents.id"],
            name="fk_research_run_steps_agent_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["role_id"],
            ["agent_roles.id"],
            name="fk_research_run_steps_role_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["model_profile_id"],
            ["agent_model_profiles.id"],
            name="fk_research_run_steps_model_profile_id",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("run_id", "sequence", name="uq_research_run_steps_run_sequence"),
        sa.CheckConstraint("sequence > 0", name="ck_research_run_steps_sequence_positive"),
        sa.CheckConstraint("role_version > 0", name="ck_research_run_steps_role_version_positive"),
        sa.CheckConstraint(
            "model_profile_version > 0",
            name="ck_research_run_steps_profile_version_positive",
        ),
        sa.CheckConstraint(
            "phase IN ('exploration', 'analysis', 'critique', 'synthesis')",
            name="ck_research_run_steps_phase",
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'running', 'succeeded', 'failed')",
            name="ck_research_run_steps_status",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(input_payload) = 'object'",
            name="ck_research_run_steps_input_object",
        ),
        sa.CheckConstraint(
            "output_payload IS NULL OR jsonb_typeof(output_payload) = 'object'",
            name="ck_research_run_steps_output_object",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(execution_metadata) = 'object'",
            name="ck_research_run_steps_metadata_object",
        ),
        sa.CheckConstraint(
            "error_code IS NULL OR length(error_code) > 0",
            name="ck_research_run_steps_error_code_not_empty",
        ),
        sa.CheckConstraint(
            "output_schema_version IS NULL OR output_schema_version > 0",
            name="ck_research_run_steps_output_schema_positive",
        ),
    )
    op.create_index("ix_research_run_steps_run_id", "research_run_steps", ["run_id"])
    op.create_index("ix_research_run_steps_agent_id", "research_run_steps", ["agent_id"])
    op.create_index("ix_research_run_steps_status", "research_run_steps", ["status"])


def downgrade() -> None:
    op.drop_index("ix_research_run_steps_status", table_name="research_run_steps")
    op.drop_index("ix_research_run_steps_agent_id", table_name="research_run_steps")
    op.drop_index("ix_research_run_steps_run_id", table_name="research_run_steps")
    op.drop_table("research_run_steps")
