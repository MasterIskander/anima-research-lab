"""add research hypotheses without seeding propositions

Revision ID: 0003_research_hypotheses
Revises: 0002_research_questions
Create Date: 2026-12-17

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = "0003_research_hypotheses"
down_revision: str | None = "0002_research_questions"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

hypothesis_status = postgresql.ENUM(
    "draft",
    "proposed",
    "under_review",
    "archived",
    name="hypothesis_status",
    create_type=False,
)


def upgrade() -> None:
    postgresql.ENUM(
        "draft",
        "proposed",
        "under_review",
        "archived",
        name="hypothesis_status",
    ).create(op.get_bind(), checkfirst=True)

    op.create_table(
        "research_hypotheses",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("question_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("statement", sa.Text(), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=True),
        sa.Column("scope", sa.Text(), nullable=True),
        sa.Column("status", hypothesis_status, nullable=False),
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
            ["question_id"],
            ["research_questions.id"],
            name="fk_research_hypotheses_question_id",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint(
            "question_id",
            "slug",
            name="uq_research_hypotheses_question_slug",
        ),
        sa.CheckConstraint("length(slug) > 0", name="ck_research_hypotheses_slug_not_empty"),
        sa.CheckConstraint("length(title) > 0", name="ck_research_hypotheses_title_not_empty"),
        sa.CheckConstraint(
            "length(statement) > 0",
            name="ck_research_hypotheses_statement_not_empty",
        ),
    )
    op.create_index(
        "ix_research_hypotheses_status",
        "research_hypotheses",
        ["status"],
    )
    op.execute(
        """
        CREATE TRIGGER trg_research_hypotheses_updated_at
        BEFORE UPDATE ON research_hypotheses
        FOR EACH ROW
        EXECUTE FUNCTION anima_set_updated_at();
        """
    )


def downgrade() -> None:
    op.execute(
        "DROP TRIGGER IF EXISTS trg_research_hypotheses_updated_at ON research_hypotheses"
    )
    op.drop_index("ix_research_hypotheses_status", table_name="research_hypotheses")
    op.drop_table("research_hypotheses")
    postgresql.ENUM(name="hypothesis_status").drop(op.get_bind(), checkfirst=True)
