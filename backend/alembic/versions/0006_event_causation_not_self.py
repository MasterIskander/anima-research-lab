"""reject an event that causes itself

Revision ID: 0006_event_causation_not_self
Revises: 0005_research_event_ledger
Create Date: 2026-12-18

0005 is already applied on the local development database, so this check
is a follow-up revision rather than an edit of that migration.

"""

from collections.abc import Sequence

from alembic import op


revision: str = "0006_event_causation_not_self"
down_revision: str | None = "0005_research_event_ledger"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_check_constraint(
        "ck_research_events_causation_not_self",
        "research_events",
        "causation_id IS DISTINCT FROM id",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_research_events_causation_not_self",
        "research_events",
        type_="check",
    )
