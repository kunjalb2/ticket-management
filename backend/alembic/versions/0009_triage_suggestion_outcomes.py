"""triage suggestion outcomes (feature 015)

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-15

Creates `triage_suggestion_outcomes` — the immutable audit record tying one
displayed AI triage recommendation to one created ticket (data-model.md,
FR-009 / Constitution Principle VII). Insert-only: no update/delete path
exists by design (research D10). No existing table is modified.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0009"
down_revision: Union[str, None] = "0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _priority_enum() -> sa.Enum:
    # Reuse the existing native ticketpriority type — same mechanism as
    # migration 0003 (one MySQL enum type, not conflicting duplicates).
    return sa.Enum(
        "low", "medium", "high", "critical", name="ticketpriority", length=10
    )


def upgrade() -> None:
    op.create_table(
        "triage_suggestion_outcomes",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "ticket_id",
            sa.BigInteger,
            sa.ForeignKey(
                "tickets.id",
                name="fk_triage_outcome_ticket",
                ondelete="CASCADE",
            ),
            nullable=False,
            unique=True,
        ),
        sa.Column("applied", sa.Boolean, nullable=False),
        sa.Column(
            "suggested_category_id",
            sa.BigInteger,
            sa.ForeignKey(
                "categories.id", name="fk_triage_outcome_category"
            ),
            nullable=True,
        ),
        sa.Column("suggested_category_name", sa.String(80), nullable=True),
        sa.Column("suggested_priority", _priority_enum(), nullable=True),
        sa.Column("suggested_summary", sa.String(300), nullable=True),
        sa.Column("suggested_rationale", sa.String(500), nullable=True),
        sa.Column("model", sa.String(100), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime,
            server_default=sa.func.now(),
            nullable=False,
        ),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
    )


def downgrade() -> None:
    op.drop_table("triage_suggestion_outcomes")
