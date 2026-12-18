"""add the append-only research event ledger

Revision ID: 0005_research_event_ledger
Revises: 0004_claims_evidence
Create Date: 2026-12-18

The subject reference is polymorphic: subject_id has no foreign key.
Existing registry rows are not backfilled.

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = "0005_research_event_ledger"
down_revision: str | None = "0004_claims_evidence"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

event_actor_type = postgresql.ENUM(
    "human",
    "agent",
    "system",
    "external",
    name="event_actor_type",
    create_type=False,
)


def upgrade() -> None:
    bind = op.get_bind()
    postgresql.ENUM(
        "human",
        "agent",
        "system",
        "external",
        name="event_actor_type",
    ).create(bind, checkfirst=True)

    op.create_table(
        "research_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("event_type", sa.String(length=120), nullable=False),
        sa.Column("schema_version", sa.Integer(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "recorded_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.Column("actor_type", event_actor_type, nullable=False),
        sa.Column("actor_id", sa.String(length=200), nullable=True),
        sa.Column("subject_type", sa.String(length=80), nullable=False),
        sa.Column("subject_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("correlation_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("causation_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "payload",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.CheckConstraint(
            "schema_version > 0",
            name="ck_research_events_schema_version_positive",
        ),
        sa.CheckConstraint(
            "length(event_type) > 0",
            name="ck_research_events_event_type_not_empty",
        ),
        sa.CheckConstraint(
            "length(subject_type) > 0",
            name="ck_research_events_subject_type_not_empty",
        ),
        sa.CheckConstraint(
            "actor_id IS NULL OR length(actor_id) > 0",
            name="ck_research_events_actor_id_not_empty",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(payload) = 'object'",
            name="ck_research_events_payload_object",
        ),
        sa.ForeignKeyConstraint(
            ["causation_id"],
            ["research_events.id"],
            name="fk_research_events_causation_id",
            ondelete="RESTRICT",
        ),
    )
    op.create_index("ix_research_events_event_type", "research_events", ["event_type"])
    op.create_index("ix_research_events_occurred_at", "research_events", ["occurred_at"])
    op.create_index("ix_research_events_recorded_at", "research_events", ["recorded_at"])
    op.create_index(
        "ix_research_events_actor",
        "research_events",
        ["actor_type", "actor_id"],
    )
    op.create_index(
        "ix_research_events_subject",
        "research_events",
        ["subject_type", "subject_id"],
    )
    op.create_index(
        "ix_research_events_correlation_id",
        "research_events",
        ["correlation_id"],
    )
    op.create_index(
        "ix_research_events_causation_id",
        "research_events",
        ["causation_id"],
    )
    op.execute(
        """
        CREATE FUNCTION anima_reject_research_event_mutation()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        BEGIN
            RAISE EXCEPTION 'The research event ledger is append-only';
        END;
        $$;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_research_events_no_update
        BEFORE UPDATE ON research_events
        FOR EACH ROW
        EXECUTE FUNCTION anima_reject_research_event_mutation();
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_research_events_no_delete
        BEFORE DELETE ON research_events
        FOR EACH ROW
        EXECUTE FUNCTION anima_reject_research_event_mutation();
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_research_events_no_delete ON research_events")
    op.execute("DROP TRIGGER IF EXISTS trg_research_events_no_update ON research_events")
    op.execute("DROP FUNCTION IF EXISTS anima_reject_research_event_mutation()")
    op.drop_index("ix_research_events_causation_id", table_name="research_events")
    op.drop_index("ix_research_events_correlation_id", table_name="research_events")
    op.drop_index("ix_research_events_subject", table_name="research_events")
    op.drop_index("ix_research_events_actor", table_name="research_events")
    op.drop_index("ix_research_events_recorded_at", table_name="research_events")
    op.drop_index("ix_research_events_occurred_at", table_name="research_events")
    op.drop_index("ix_research_events_event_type", table_name="research_events")
    op.drop_table("research_events")
    postgresql.ENUM(name="event_actor_type").drop(op.get_bind(), checkfirst=True)
