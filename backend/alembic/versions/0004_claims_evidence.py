"""add claims, evidence, and their relations

Revision ID: 0004_claims_evidence
Revises: 0003_research_hypotheses
Create Date: 2026-12-18

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = "0004_claims_evidence"
down_revision: str | None = "0003_research_hypotheses"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

claim_status = postgresql.ENUM(
    "proposed",
    "supported",
    "challenged",
    "mixed",
    "unresolved",
    "rejected",
    name="claim_status",
    create_type=False,
)
evidence_type = postgresql.ENUM(
    "source_document",
    "research_paper",
    "dataset",
    "experiment",
    "observation",
    "model_output",
    "other",
    name="evidence_type",
    create_type=False,
)
claim_evidence_relation = postgresql.ENUM(
    "supports",
    "challenges",
    "contextualizes",
    name="claim_evidence_relation",
    create_type=False,
)


def upgrade() -> None:
    bind = op.get_bind()
    postgresql.ENUM(
        "proposed",
        "supported",
        "challenged",
        "mixed",
        "unresolved",
        "rejected",
        name="claim_status",
    ).create(bind, checkfirst=True)
    postgresql.ENUM(
        "source_document",
        "research_paper",
        "dataset",
        "experiment",
        "observation",
        "model_output",
        "other",
        name="evidence_type",
    ).create(bind, checkfirst=True)
    postgresql.ENUM(
        "supports",
        "challenges",
        "contextualizes",
        name="claim_evidence_relation",
    ).create(bind, checkfirst=True)

    op.create_table(
        "research_claims",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("question_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("hypothesis_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("statement", sa.Text(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=True),
        sa.Column("status", claim_status, nullable=False),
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
            name="fk_research_claims_question_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["hypothesis_id"],
            ["research_hypotheses.id"],
            name="fk_research_claims_hypothesis_id",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("question_id", "slug", name="uq_research_claims_question_slug"),
        sa.CheckConstraint("length(slug) > 0", name="ck_research_claims_slug_not_empty"),
        sa.CheckConstraint("length(statement) > 0", name="ck_research_claims_statement_not_empty"),
    )
    op.create_index("ix_research_claims_question_id", "research_claims", ["question_id"])
    op.create_index("ix_research_claims_hypothesis_id", "research_claims", ["hypothesis_id"])
    op.create_index("ix_research_claims_status", "research_claims", ["status"])
    op.create_table(
        "research_evidence",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("evidence_type", evidence_type, nullable=False),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("source_reference", sa.Text(), nullable=True),
        sa.Column("methodology", sa.Text(), nullable=True),
        sa.Column(
            "provenance",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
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
        sa.UniqueConstraint("slug", name="uq_research_evidence_slug"),
        sa.CheckConstraint("length(slug) > 0", name="ck_research_evidence_slug_not_empty"),
        sa.CheckConstraint("length(title) > 0", name="ck_research_evidence_title_not_empty"),
        sa.CheckConstraint(
            "length(description) > 0",
            name="ck_research_evidence_description_not_empty",
        ),
    )
    op.create_index("ix_research_evidence_evidence_type", "research_evidence", ["evidence_type"])
    op.create_table(
        "research_claim_evidence",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("claim_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("evidence_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("relation", claim_evidence_relation, nullable=False),
        sa.Column("rationale", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["claim_id"],
            ["research_claims.id"],
            name="fk_research_claim_evidence_claim_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["evidence_id"],
            ["research_evidence.id"],
            name="fk_research_claim_evidence_evidence_id",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint(
            "claim_id",
            "evidence_id",
            "relation",
            name="uq_research_claim_evidence_relation",
        ),
    )
    op.create_index(
        "ix_research_claim_evidence_claim_id",
        "research_claim_evidence",
        ["claim_id"],
    )
    op.create_index(
        "ix_research_claim_evidence_evidence_id",
        "research_claim_evidence",
        ["evidence_id"],
    )
    op.execute(
        """
        CREATE TRIGGER trg_research_claims_updated_at
        BEFORE UPDATE ON research_claims
        FOR EACH ROW
        EXECUTE FUNCTION anima_set_updated_at();
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_research_evidence_updated_at
        BEFORE UPDATE ON research_evidence
        FOR EACH ROW
        EXECUTE FUNCTION anima_set_updated_at();
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_research_evidence_updated_at ON research_evidence")
    op.execute("DROP TRIGGER IF EXISTS trg_research_claims_updated_at ON research_claims")
    op.drop_index(
        "ix_research_claim_evidence_evidence_id",
        table_name="research_claim_evidence",
    )
    op.drop_index("ix_research_claim_evidence_claim_id", table_name="research_claim_evidence")
    op.drop_table("research_claim_evidence")
    op.drop_index("ix_research_evidence_evidence_type", table_name="research_evidence")
    op.drop_table("research_evidence")
    op.drop_index("ix_research_claims_status", table_name="research_claims")
    op.drop_index("ix_research_claims_hypothesis_id", table_name="research_claims")
    op.drop_index("ix_research_claims_question_id", table_name="research_claims")
    op.drop_table("research_claims")
    postgresql.ENUM(name="claim_evidence_relation").drop(op.get_bind(), checkfirst=True)
    postgresql.ENUM(name="evidence_type").drop(op.get_bind(), checkfirst=True)
    postgresql.ENUM(name="claim_status").drop(op.get_bind(), checkfirst=True)
