"""create the research registry and register PROJECT SENTIENCE

Revision ID: 0001_research_registry
Revises:
Create Date: 2026-12-17

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = "0001_research_registry"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PROJECT_SENTIENCE_ID = "3f1a9c2e-6b47-4d58-8e21-9c0b7a4d2f18"
PROJECT_SENTIENCE_DESCRIPTION = (
    "Investigating the evidence, theories and limits of attributing "
    "subjective experience to artificial systems."
)

programme_status = postgresql.ENUM(
    "preparing",
    "active",
    "paused",
    "completed",
    "archived",
    name="programme_status",
    create_type=False,
)
project_status = postgresql.ENUM(
    "draft",
    "active",
    "paused",
    "completed",
    "archived",
    name="project_status",
    create_type=False,
)


def upgrade() -> None:
    bind = op.get_bind()
    postgresql.ENUM(
        "preparing",
        "active",
        "paused",
        "completed",
        "archived",
        name="programme_status",
    ).create(bind, checkfirst=True)
    postgresql.ENUM(
        "draft",
        "active",
        "paused",
        "completed",
        "archived",
        name="project_status",
    ).create(bind, checkfirst=True)

    op.create_table(
        "research_programmes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("status", programme_status, nullable=False),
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
        sa.UniqueConstraint("slug", name="uq_research_programmes_slug"),
        sa.CheckConstraint("length(slug) > 0", name="ck_research_programmes_slug_not_empty"),
        sa.CheckConstraint("length(title) > 0", name="ck_research_programmes_title_not_empty"),
    )
    op.create_table(
        "research_projects",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("programme_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("status", project_status, nullable=False),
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
            ["programme_id"],
            ["research_programmes.id"],
            name="fk_research_projects_programme_id",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("slug", name="uq_research_projects_slug"),
        sa.CheckConstraint("length(slug) > 0", name="ck_research_projects_slug_not_empty"),
        sa.CheckConstraint("length(title) > 0", name="ck_research_projects_title_not_empty"),
    )
    op.create_index(
        "ix_research_projects_programme_id",
        "research_projects",
        ["programme_id"],
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION anima_set_updated_at()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        BEGIN
            NEW.updated_at = now();
            RETURN NEW;
        END;
        $$;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_research_programmes_updated_at
        BEFORE UPDATE ON research_programmes
        FOR EACH ROW
        EXECUTE FUNCTION anima_set_updated_at();
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_research_projects_updated_at
        BEFORE UPDATE ON research_projects
        FOR EACH ROW
        EXECUTE FUNCTION anima_set_updated_at();
        """
    )
    op.execute(
        sa.text(
            """
            INSERT INTO research_programmes (id, slug, title, description, status)
            VALUES (
                CAST(:id AS uuid),
                :slug,
                :title,
                :description,
                CAST(:status AS programme_status)
            )
            ON CONFLICT (slug) DO NOTHING
            """
        ).bindparams(
            id=PROJECT_SENTIENCE_ID,
            slug="project-sentience",
            title="PROJECT SENTIENCE",
            description=PROJECT_SENTIENCE_DESCRIPTION,
            status="preparing",
        )
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_research_projects_updated_at ON research_projects")
    op.execute("DROP TRIGGER IF EXISTS trg_research_programmes_updated_at ON research_programmes")
    op.drop_index("ix_research_projects_programme_id", table_name="research_projects")
    op.drop_table("research_projects")
    op.drop_table("research_programmes")
    op.execute("DROP FUNCTION IF EXISTS anima_set_updated_at()")
    postgresql.ENUM(name="project_status").drop(op.get_bind(), checkfirst=True)
    postgresql.ENUM(name="programme_status").drop(op.get_bind(), checkfirst=True)
