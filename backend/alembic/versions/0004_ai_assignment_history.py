"""AI assignment history (feature 004 — data-model.md).

Alters `ticket_history` only:
- `event_type` ENUM gains `ai_assigned` / `ai_fallback` (additive).
- `actor_id` becomes nullable (AI events have no human actor).
- new nullable `detail` JSON column.

Downgrade policy: rows written by this feature (`actor_id IS NULL`) are
deleted before restoring `actor_id NOT NULL`, then the 003 enum value set
is restored.

Revision ID: 0004
Revises: 0003
Create Date: 2026-10-31
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# The 003 value set — restored verbatim on downgrade.
history_event_type_003 = sa.Enum(
    "created",
    "approved",
    "rejected",
    "assigned",
    "reassigned",
    "status_changed",
    name="historyeventtype",
    length=20,
)

# Additive: the two AI event values join the 003 set (native MySQL ENUM(20)).
history_event_type_004 = sa.Enum(
    "created",
    "approved",
    "rejected",
    "assigned",
    "reassigned",
    "status_changed",
    "ai_assigned",
    "ai_fallback",
    name="historyeventtype",
    length=20,
)


def upgrade() -> None:
    op.alter_column(
        "ticket_history",
        "event_type",
        existing_type=history_event_type_003,
        type_=history_event_type_004,
        existing_nullable=False,
    )
    op.alter_column(
        "ticket_history",
        "actor_id",
        existing_type=sa.BigInteger(),
        nullable=True,
    )
    op.add_column(
        "ticket_history",
        sa.Column("detail", sa.JSON(), nullable=True),
    )


def downgrade() -> None:
    # This feature's rows are exactly the ones with no human actor; they
    # cannot satisfy the restored NOT NULL constraint, so remove them.
    op.execute("DELETE FROM ticket_history WHERE actor_id IS NULL")
    op.drop_column("ticket_history", "detail")
    # MySQL refuses to MODIFY a column participating in a foreign key
    # (error 1832) — drop the constraint, restore NOT NULL, re-create it.
    op.drop_constraint(
        "fk_ticket_history_actor", "ticket_history", type_="foreignkey"
    )
    op.alter_column(
        "ticket_history",
        "actor_id",
        existing_type=sa.BigInteger(),
        nullable=False,
    )
    op.create_foreign_key(
        "fk_ticket_history_actor", "ticket_history", "users", ["actor_id"], ["id"]
    )
    op.alter_column(
        "ticket_history",
        "event_type",
        existing_type=history_event_type_004,
        type_=history_event_type_003,
        existing_nullable=False,
    )
