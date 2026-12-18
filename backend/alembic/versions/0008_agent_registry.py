"""add the agent and role registry

Revision ID: 0008_agent_registry
Revises: 0007_research_runs
Create Date: 2026-12-18

Seeds five role definitions. Does not seed agents, assignments, or events.

"""

import json
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.domain.agents import default_role_definitions


revision: str = "0008_agent_registry"
down_revision: str | None = "0007_research_runs"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

agent_type = postgresql.ENUM("internal", "external", name="agent_type", create_type=False)
agent_status = postgresql.ENUM(
    "draft",
    "active",
    "disabled",
    "archived",
    name="agent_status",
    create_type=False,
)
agent_role_status = postgresql.ENUM(
    "draft",
    "active",
    "deprecated",
    name="agent_role_status",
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
    bind = op.get_bind()
    postgresql.ENUM("internal", "external", name="agent_type").create(bind, checkfirst=True)
    postgresql.ENUM("draft", "active", "disabled", "archived", name="agent_status").create(
        bind,
        checkfirst=True,
    )
    postgresql.ENUM("draft", "active", "deprecated", name="agent_role_status").create(
        bind,
        checkfirst=True,
    )
    op.execute(
        """
        CREATE FUNCTION anima_jsonb_string_array(value jsonb)
        RETURNS boolean
        LANGUAGE sql
        IMMUTABLE
        AS $$
            SELECT jsonb_typeof(value) = 'array'
                AND NOT EXISTS (
                    SELECT 1
                    FROM jsonb_array_elements(value) AS element
                    WHERE jsonb_typeof(element) <> 'string'
                );
        $$;
        """
    )
    op.create_table(
        "agents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("display_name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("agent_type", agent_type, nullable=False),
        sa.Column("status", agent_status, nullable=False),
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
        sa.UniqueConstraint("slug", name="uq_agents_slug"),
        sa.CheckConstraint("length(slug) > 0", name="ck_agents_slug_not_empty"),
        sa.CheckConstraint("length(display_name) > 0", name="ck_agents_display_name_not_empty"),
    )
    op.create_index("ix_agents_agent_type", "agents", ["agent_type"])
    op.create_index("ix_agents_status", "agents", ["status"])
    op.create_table(
        "agent_roles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("role_key", sa.String(length=80), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("responsibilities", postgresql.JSONB(), nullable=False),
        sa.Column("constraints", postgresql.JSONB(), nullable=False),
        sa.Column("status", agent_role_status, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("role_key", "version", name="uq_agent_roles_key_version"),
        sa.CheckConstraint("length(role_key) > 0", name="ck_agent_roles_key_not_empty"),
        sa.CheckConstraint("version > 0", name="ck_agent_roles_version_positive"),
        sa.CheckConstraint("length(title) > 0", name="ck_agent_roles_title_not_empty"),
        sa.CheckConstraint("length(description) > 0", name="ck_agent_roles_description_not_empty"),
        sa.CheckConstraint(
            "anima_jsonb_string_array(responsibilities)",
            name="ck_agent_roles_responsibilities_strings",
        ),
        sa.CheckConstraint(
            "anima_jsonb_string_array(constraints)",
            name="ck_agent_roles_constraints_strings",
        ),
    )
    op.create_index("ix_agent_roles_role_key", "agent_roles", ["role_key"])
    op.create_index("ix_agent_roles_status", "agent_roles", ["status"])
    op.create_table(
        "agent_role_assignments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("agent_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("assigned_by_type", event_actor_type, nullable=False),
        sa.Column("assigned_by_id", sa.String(length=200), nullable=True),
        sa.ForeignKeyConstraint(
            ["agent_id"],
            ["agents.id"],
            name="fk_agent_role_assignments_agent_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["role_id"],
            ["agent_roles.id"],
            name="fk_agent_role_assignments_role_id",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "assigned_by_id IS NULL OR length(assigned_by_id) > 0",
            name="ck_agent_role_assignments_actor_id_not_empty",
        ),
        sa.CheckConstraint(
            "revoked_at IS NULL OR revoked_at >= assigned_at",
            name="ck_agent_role_assignments_revoked_after_assigned",
        ),
    )
    op.create_index(
        "ix_agent_role_assignments_agent_id",
        "agent_role_assignments",
        ["agent_id"],
    )
    op.create_index(
        "ix_agent_role_assignments_role_id",
        "agent_role_assignments",
        ["role_id"],
    )
    op.create_index(
        "uq_agent_role_assignments_active",
        "agent_role_assignments",
        ["agent_id", "role_id"],
        unique=True,
        postgresql_where=sa.text("revoked_at IS NULL"),
    )
    op.execute(
        """
        CREATE TRIGGER trg_agents_updated_at
        BEFORE UPDATE ON agents
        FOR EACH ROW
        EXECUTE FUNCTION anima_set_updated_at();
        """
    )
    op.execute(
        """
        CREATE FUNCTION anima_reject_agent_role_definition_change()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        BEGIN
            IF NEW.role_key IS DISTINCT FROM OLD.role_key
                OR NEW.version IS DISTINCT FROM OLD.version
                OR NEW.title IS DISTINCT FROM OLD.title
                OR NEW.description IS DISTINCT FROM OLD.description
                OR NEW.responsibilities IS DISTINCT FROM OLD.responsibilities
                OR NEW.constraints IS DISTINCT FROM OLD.constraints
                OR NEW.created_at IS DISTINCT FROM OLD.created_at
                OR NEW.id IS DISTINCT FROM OLD.id
            THEN
                RAISE EXCEPTION 'Agent role versions are immutable; create a new version';
            END IF;
            RETURN NEW;
        END;
        $$;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_agent_roles_definition_immutable
        BEFORE UPDATE ON agent_roles
        FOR EACH ROW
        EXECUTE FUNCTION anima_reject_agent_role_definition_change();
        """
    )
    for role in default_role_definitions():
        op.execute(
            sa.text(
                """
                INSERT INTO agent_roles (
                    id, role_key, version, title, description,
                    responsibilities, constraints, status
                ) VALUES (
                    :id, :role_key, :version, :title, :description,
                    CAST(:responsibilities AS jsonb),
                    CAST(:constraints AS jsonb),
                    CAST(:status AS agent_role_status)
                )
                ON CONFLICT ON CONSTRAINT uq_agent_roles_key_version DO NOTHING
                """
            ).bindparams(
                id=role["id"],
                role_key=role["role_key"],
                version=role["version"],
                title=role["title"],
                description=role["description"],
                responsibilities=json.dumps(role["responsibilities"]),
                constraints=json.dumps(role["constraints"]),
                status=role["status"].value,
            )
        )


def downgrade() -> None:
    op.execute(
        "DROP TRIGGER IF EXISTS trg_agent_roles_definition_immutable ON agent_roles"
    )
    op.execute("DROP FUNCTION IF EXISTS anima_reject_agent_role_definition_change()")
    op.execute("DROP TRIGGER IF EXISTS trg_agents_updated_at ON agents")
    op.drop_index("uq_agent_role_assignments_active", table_name="agent_role_assignments")
    op.drop_index("ix_agent_role_assignments_role_id", table_name="agent_role_assignments")
    op.drop_index("ix_agent_role_assignments_agent_id", table_name="agent_role_assignments")
    op.drop_table("agent_role_assignments")
    op.drop_index("ix_agent_roles_status", table_name="agent_roles")
    op.drop_index("ix_agent_roles_role_key", table_name="agent_roles")
    op.drop_table("agent_roles")
    op.drop_index("ix_agents_status", table_name="agents")
    op.drop_index("ix_agents_agent_type", table_name="agents")
    op.drop_table("agents")
    op.execute("DROP FUNCTION IF EXISTS anima_jsonb_string_array(jsonb)")
    postgresql.ENUM(name="agent_role_status").drop(op.get_bind(), checkfirst=True)
    postgresql.ENUM(name="agent_status").drop(op.get_bind(), checkfirst=True)
    postgresql.ENUM(name="agent_type").drop(op.get_bind(), checkfirst=True)
