"""add versioned agent model profiles

Revision ID: 0009_agent_model_profiles
Revises: 0008_agent_registry
Create Date: 2026-12-18

Does not seed profiles, agents, or events.

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = "0009_agent_model_profiles"
down_revision: str | None = "0008_agent_registry"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

profile_status = postgresql.ENUM(
    "draft",
    "active",
    "deprecated",
    "archived",
    name="agent_model_profile_status",
    create_type=False,
)


def upgrade() -> None:
    bind = op.get_bind()
    postgresql.ENUM(
        "draft",
        "active",
        "deprecated",
        "archived",
        name="agent_model_profile_status",
    ).create(bind, checkfirst=True)
    op.execute(
        """
        CREATE FUNCTION anima_jsonb_keys_are_public(value jsonb)
        RETURNS boolean
        LANGUAGE plpgsql
        IMMUTABLE
        AS $$
        DECLARE
            object_key text;
            canonical text;
            element jsonb;
        BEGIN
            IF jsonb_typeof(value) = 'object' THEN
                FOR object_key IN SELECT jsonb_object_keys(value)
                LOOP
                    canonical := lower(regexp_replace(object_key, '[^a-zA-Z0-9]', '', 'g'));
                    IF canonical <> '' AND (
                        canonical LIKE '%accesstoken%'
                        OR canonical LIKE '%apikey%'
                        OR canonical LIKE '%authorisation%'
                        OR canonical LIKE '%authorization%'
                        OR canonical LIKE '%chainofthought%'
                        OR canonical LIKE '%credential%'
                        OR canonical LIKE '%hiddenreasoning%'
                        OR canonical LIKE '%internalreasoning%'
                        OR canonical LIKE '%password%'
                        OR canonical LIKE '%privatekey%'
                        OR canonical LIKE '%privateprompt%'
                        OR canonical LIKE '%refreshtoken%'
                        OR canonical LIKE '%secret%'
                        OR canonical LIKE '%systemprompt%'
                        OR (
                            canonical LIKE '%token%'
                            AND canonical NOT IN ('maxtokens', 'maxnewtokens', 'maxoutputtokens')
                        )
                    ) THEN
                        RETURN false;
                    END IF;
                    IF NOT anima_jsonb_keys_are_public(value -> object_key) THEN
                        RETURN false;
                    END IF;
                END LOOP;
                RETURN true;
            ELSIF jsonb_typeof(value) = 'array' THEN
                FOR element IN SELECT jsonb_array_elements(value)
                LOOP
                    IF NOT anima_jsonb_keys_are_public(element) THEN
                        RETURN false;
                    END IF;
                END LOOP;
                RETURN true;
            END IF;
            RETURN true;
        END;
        $$;
        """
    )
    op.create_table(
        "agent_model_profiles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("agent_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("profile_key", sa.String(length=80), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("provider_key", sa.String(length=80), nullable=False),
        sa.Column("model_key", sa.String(length=120), nullable=False),
        sa.Column("display_name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("configuration", postgresql.JSONB(), nullable=False),
        sa.Column("status", profile_status, nullable=False),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.false()),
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
        sa.ForeignKeyConstraint(
            ["agent_id"],
            ["agents.id"],
            name="fk_agent_model_profiles_agent_id",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint(
            "agent_id",
            "profile_key",
            "version",
            name="uq_agent_model_profiles_agent_key_version",
        ),
        sa.CheckConstraint("length(profile_key) > 0", name="ck_agent_model_profiles_key_not_empty"),
        sa.CheckConstraint("version > 0", name="ck_agent_model_profiles_version_positive"),
        sa.CheckConstraint(
            "length(provider_key) > 0",
            name="ck_agent_model_profiles_provider_not_empty",
        ),
        sa.CheckConstraint("length(model_key) > 0", name="ck_agent_model_profiles_model_not_empty"),
        sa.CheckConstraint(
            "length(display_name) > 0",
            name="ck_agent_model_profiles_display_name_not_empty",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(configuration) = 'object'",
            name="ck_agent_model_profiles_configuration_object",
        ),
        sa.CheckConstraint(
            "anima_jsonb_keys_are_public(configuration)",
            name="ck_agent_model_profiles_configuration_public",
        ),
        sa.CheckConstraint(
            "is_default = false OR status = 'active'::agent_model_profile_status",
            name="ck_agent_model_profiles_default_is_active",
        ),
    )
    op.create_index(
        "ix_agent_model_profiles_agent_id",
        "agent_model_profiles",
        ["agent_id"],
    )
    op.create_index(
        "ix_agent_model_profiles_provider_key",
        "agent_model_profiles",
        ["provider_key"],
    )
    op.create_index("ix_agent_model_profiles_status", "agent_model_profiles", ["status"])
    op.create_index(
        "ix_agent_model_profiles_profile_key",
        "agent_model_profiles",
        ["profile_key"],
    )
    op.create_index(
        "uq_agent_model_profiles_active_key",
        "agent_model_profiles",
        ["agent_id", "profile_key"],
        unique=True,
        postgresql_where=sa.text("status = 'active'::agent_model_profile_status"),
    )
    op.create_index(
        "uq_agent_model_profiles_default",
        "agent_model_profiles",
        ["agent_id"],
        unique=True,
        postgresql_where=sa.text(
            "is_default AND status = 'active'::agent_model_profile_status"
        ),
    )
    op.execute(
        """
        CREATE TRIGGER trg_agent_model_profiles_updated_at
        BEFORE UPDATE ON agent_model_profiles
        FOR EACH ROW
        EXECUTE FUNCTION anima_set_updated_at();
        """
    )
    op.execute(
        """
        CREATE FUNCTION anima_reject_model_profile_definition_change()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        BEGIN
            IF NEW.agent_id IS DISTINCT FROM OLD.agent_id
                OR NEW.profile_key IS DISTINCT FROM OLD.profile_key
                OR NEW.version IS DISTINCT FROM OLD.version
                OR NEW.provider_key IS DISTINCT FROM OLD.provider_key
                OR NEW.model_key IS DISTINCT FROM OLD.model_key
                OR NEW.display_name IS DISTINCT FROM OLD.display_name
                OR NEW.description IS DISTINCT FROM OLD.description
                OR NEW.configuration IS DISTINCT FROM OLD.configuration
                OR NEW.created_at IS DISTINCT FROM OLD.created_at
                OR NEW.id IS DISTINCT FROM OLD.id
            THEN
                RAISE EXCEPTION 'Model profile versions are immutable; create a new version';
            END IF;
            RETURN NEW;
        END;
        $$;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_agent_model_profiles_definition_immutable
        BEFORE UPDATE ON agent_model_profiles
        FOR EACH ROW
        EXECUTE FUNCTION anima_reject_model_profile_definition_change();
        """
    )
    op.execute(
        """
        CREATE FUNCTION anima_reject_secret_model_configuration()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        BEGIN
            IF NOT anima_jsonb_keys_are_public(NEW.configuration) THEN
                RAISE EXCEPTION 'Model profile configuration contains restricted information';
            END IF;
            RETURN NEW;
        END;
        $$;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_agent_model_profiles_configuration_public
        BEFORE INSERT OR UPDATE ON agent_model_profiles
        FOR EACH ROW
        EXECUTE FUNCTION anima_reject_secret_model_configuration();
        """
    )


def downgrade() -> None:
    op.execute(
        "DROP TRIGGER IF EXISTS trg_agent_model_profiles_configuration_public "
        "ON agent_model_profiles"
    )
    op.execute("DROP FUNCTION IF EXISTS anima_reject_secret_model_configuration()")
    op.execute(
        "DROP TRIGGER IF EXISTS trg_agent_model_profiles_definition_immutable "
        "ON agent_model_profiles"
    )
    op.execute("DROP FUNCTION IF EXISTS anima_reject_model_profile_definition_change()")
    op.execute("DROP TRIGGER IF EXISTS trg_agent_model_profiles_updated_at ON agent_model_profiles")
    op.drop_index("uq_agent_model_profiles_default", table_name="agent_model_profiles")
    op.drop_index("uq_agent_model_profiles_active_key", table_name="agent_model_profiles")
    op.drop_index("ix_agent_model_profiles_profile_key", table_name="agent_model_profiles")
    op.drop_index("ix_agent_model_profiles_status", table_name="agent_model_profiles")
    op.drop_index("ix_agent_model_profiles_provider_key", table_name="agent_model_profiles")
    op.drop_index("ix_agent_model_profiles_agent_id", table_name="agent_model_profiles")
    op.drop_table("agent_model_profiles")
    op.execute("DROP FUNCTION IF EXISTS anima_jsonb_keys_are_public(jsonb)")
    postgresql.ENUM(name="agent_model_profile_status").drop(op.get_bind(), checkfirst=True)
