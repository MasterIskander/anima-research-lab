"""add research questions and the first PROJECT SENTIENCE project

Revision ID: 0002_research_questions
Revises: 0001_research_registry
Create Date: 2026-12-17

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = "0002_research_questions"
down_revision: str | None = "0001_research_registry"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PROJECT_ID = "8c4e2b17-5a63-4f90-9d2e-1b7a6c3e4f80"
QUESTION_ID = "b7d1e4a2-3c58-4e16-a9f0-6d2b8c4e1a73"
PROJECT_DESCRIPTION = (
    "An investigation into the types of observable evidence, theoretical "
    "frameworks and methodological limitations relevant to evaluating claims "
    "of subjective experience in artificial systems."
)
QUESTION_TITLE = (
    "What evidence could justify attributing subjective experience to an artificial system?"
)
QUESTION_DESCRIPTION = (
    "Identify and critically evaluate observable evidence and methodological "
    "criteria that could support or weaken the attribution of subjective "
    "experience to artificial systems. Distinguish behavioral reports, "
    "functional capabilities, metacognitive processes, architectural properties "
    "and other potentially relevant evidence."
)

question_status = postgresql.ENUM(
    "open",
    "investigating",
    "answered",
    "suspended",
    "archived",
    name="question_status",
    create_type=False,
)
question_priority = postgresql.ENUM(
    "low",
    "normal",
    "high",
    name="question_priority",
    create_type=False,
)


def upgrade() -> None:
    bind = op.get_bind()
    postgresql.ENUM(
        "open",
        "investigating",
        "answered",
        "suspended",
        "archived",
        name="question_status",
    ).create(bind, checkfirst=True)
    postgresql.ENUM(
        "low",
        "normal",
        "high",
        name="question_priority",
    ).create(bind, checkfirst=True)

    op.create_table(
        "research_questions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("status", question_status, nullable=False),
        sa.Column("priority", question_priority, nullable=False),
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
            ["project_id"],
            ["research_projects.id"],
            name="fk_research_questions_project_id",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint(
            "project_id",
            "slug",
            name="uq_research_questions_project_slug",
        ),
        sa.CheckConstraint("length(slug) > 0", name="ck_research_questions_slug_not_empty"),
        sa.CheckConstraint("length(title) > 0", name="ck_research_questions_title_not_empty"),
    )
    op.create_index(
        "ix_research_questions_status",
        "research_questions",
        ["status"],
    )
    op.execute(
        """
        CREATE TRIGGER trg_research_questions_updated_at
        BEFORE UPDATE ON research_questions
        FOR EACH ROW
        EXECUTE FUNCTION anima_set_updated_at();
        """
    )
    op.execute(
        sa.text(
            """
            INSERT INTO research_projects (id, programme_id, slug, title, description, status)
            SELECT
                CAST(:id AS uuid),
                programme.id,
                :slug,
                :title,
                :description,
                CAST(:status AS project_status)
            FROM research_programmes AS programme
            WHERE programme.slug = 'project-sentience'
            ON CONFLICT (slug) DO NOTHING
            """
        ).bindparams(
            id=PROJECT_ID,
            slug="ai-subjective-experience-evidence",
            title="Evidence for AI Subjective Experience",
            description=PROJECT_DESCRIPTION,
            status="active",
        )
    )
    op.execute(
        sa.text(
            """
            INSERT INTO research_questions (
                id, project_id, slug, title, description, status, priority
            )
            SELECT
                CAST(:id AS uuid),
                project.id,
                :slug,
                :title,
                :description,
                CAST(:status AS question_status),
                CAST(:priority AS question_priority)
            FROM research_projects AS project
            WHERE project.slug = 'ai-subjective-experience-evidence'
            ON CONFLICT ON CONSTRAINT uq_research_questions_project_slug DO NOTHING
            """
        ).bindparams(
            id=QUESTION_ID,
            slug="operational-evidence-criteria",
            title=QUESTION_TITLE,
            description=QUESTION_DESCRIPTION,
            status="open",
            priority="high",
        )
    )


def downgrade() -> None:
    op.execute(
        "DROP TRIGGER IF EXISTS trg_research_questions_updated_at ON research_questions"
    )
    op.drop_index("ix_research_questions_status", table_name="research_questions")
    op.drop_table("research_questions")
    op.execute(
        "DELETE FROM research_projects WHERE slug = 'ai-subjective-experience-evidence'"
    )
    postgresql.ENUM(name="question_priority").drop(op.get_bind(), checkfirst=True)
    postgresql.ENUM(name="question_status").drop(op.get_bind(), checkfirst=True)
