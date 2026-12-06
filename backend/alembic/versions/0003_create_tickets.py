"""Create tickets + ticket_history (feature 003 — data-model.md).

Revision ID: 0003
Revises: 0002
Create Date: 2026-10-31
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

MYSQL_KWARGS = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}

ticket_status = sa.Enum(
    "open",
    "pending_approval",
    "in_progress",
    "on_hold",
    "done",
    "rejected",
    name="ticketstatus",
    length=20,
)
ticket_priority = sa.Enum(
    "low", "medium", "high", "critical", name="ticketpriority", length=10
)
history_event_type = sa.Enum(
    "created",
    "approved",
    "rejected",
    "assigned",
    "reassigned",
    "status_changed",
    name="historyeventtype",
    length=20,
)


def upgrade() -> None:
    op.create_table(
        "tickets",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("category_id", sa.BigInteger(), nullable=False),
        sa.Column("description", sa.String(length=2000), nullable=False),
        sa.Column("priority", ticket_priority, nullable=False),
        sa.Column("status", ticket_status, nullable=False),
        sa.Column("created_by", sa.BigInteger(), nullable=False),
        sa.Column("assigned_to", sa.BigInteger(), nullable=True),
        sa.Column("rejection_reason", sa.String(length=500), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(
            ["category_id"], ["categories.id"], name="fk_tickets_category"
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name="fk_tickets_created_by"
        ),
        sa.ForeignKeyConstraint(
            ["assigned_to"], ["users.id"], name="fk_tickets_assigned_to"
        ),
        **MYSQL_KWARGS,
    )
    op.create_index("ix_tickets_status", "tickets", ["status"])
    op.create_index("ix_tickets_assigned_to", "tickets", ["assigned_to"])
    op.create_index("ix_tickets_created_by", "tickets", ["created_by"])
    op.create_index("ix_tickets_category_id", "tickets", ["category_id"])

    op.create_table(
        "ticket_history",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("ticket_id", sa.BigInteger(), nullable=False),
        sa.Column("event_type", history_event_type, nullable=False),
        sa.Column("actor_id", sa.BigInteger(), nullable=False),
        sa.Column("from_status", ticket_status, nullable=True),
        sa.Column("to_status", ticket_status, nullable=True),
        sa.Column("previous_assignee_id", sa.BigInteger(), nullable=True),
        sa.Column("new_assignee_id", sa.BigInteger(), nullable=True),
        sa.Column("reason", sa.String(length=500), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(
            ["ticket_id"], ["tickets.id"], name="fk_ticket_history_ticket"
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"], ["users.id"], name="fk_ticket_history_actor"
        ),
        sa.ForeignKeyConstraint(
            ["previous_assignee_id"],
            ["users.id"],
            name="fk_ticket_history_prev_assignee",
        ),
        sa.ForeignKeyConstraint(
            ["new_assignee_id"], ["users.id"], name="fk_ticket_history_new_assignee"
        ),
        **MYSQL_KWARGS,
    )
    op.create_index(
        "ix_ticket_history_ticket_id", "ticket_history", ["ticket_id"]
    )
    op.create_index(
        "ix_ticket_history_created_at_id", "ticket_history", ["created_at", "id"]
    )


def downgrade() -> None:
    # Tables drop their indexes and FK constraints with them — MySQL refuses
    # to drop an index that a foreign key still relies on.
    op.drop_table("ticket_history")
    op.drop_table("tickets")
    history_event_type.drop(op.get_bind(), checkfirst=True)
    ticket_priority.drop(op.get_bind(), checkfirst=True)
    ticket_status.drop(op.get_bind(), checkfirst=True)
