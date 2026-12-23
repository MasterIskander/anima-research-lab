"""mark system and laboratory agents

Revision ID: 0011_agent_origin
Revises: 0010_research_run_steps
Create Date: 2026-12-23

Adds origin so demonstration agents stay system resources. Does not seed agents.

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = "0011_agent_origin"
down_revision: str | None = "0010_research_run_steps"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SYSTEM_SLUGS = (
    "sentience-explorer",
    "sentience-analyst",
    "sentience-critic",
    "sentience-synthesizer",
)


def upgrade() -> None:
    bind = op.get_bind()
    postgresql.ENUM("system", "laboratory", name="agent_origin").create(bind, checkfirst=True)
    agent_origin = postgresql.ENUM(
        "system",
        "laboratory",
        name="agent_origin",
        create_type=False,
    )
    op.add_column(
        "agents",
        sa.Column(
            "origin",
            agent_origin,
            nullable=False,
            server_default="laboratory",
        ),
    )
    op.execute(
        sa.text(
            "UPDATE agents SET origin = 'system' WHERE slug IN "
            "('sentience-explorer', 'sentience-analyst', 'sentience-critic', 'sentience-synthesizer')"
        )
    )
    op.create_index("ix_agents_origin", "agents", ["origin"])


def downgrade() -> None:
    op.drop_index("ix_agents_origin", table_name="agents")
    op.drop_column("agents", "origin")
    postgresql.ENUM(name="agent_origin").drop(op.get_bind(), checkfirst=True)
