"""Ticket comments and notifications (feature 008 — data-model.md).

Creates `ticket_comments` and `notifications` tables and additively extends
the `ticket_history.event_type` native ENUM with `commented` (research D5).

Downgrade policy: the enum restores the 004 value set verbatim; both tables
are dropped (any rows referencing them go with them — comments and
notifications are not deleted by code, only by schema teardown).

Revision ID: 0006
Revises: 0005
Create Date: 2026-11-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

MYSQL_KWARGS = {
    "mysql_engine": "InnoDB",
    "mysql_charset": "utf8mb4",
    "mysql_collate": "utf8mb4_unicode_ci",
}

# The 004 value set — restored verbatim on downgrade (same pattern as 0004).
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

# Additive: `commented` joins the 004 set (native MySQL ENUM(20)).
history_event_type_006 = sa.Enum(
    "created",
    "approved",
    "rejected",
    "assigned",
    "reassigned",
    "status_changed",
    "commented",
    "ai_assigned",
    "ai_fallback",
    name="historyeventtype",
    length=20,
)


def upgrade() -> None:
    op.create_table(
        "ticket_comments",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("ticket_id", sa.BigInteger(), nullable=False),
        sa.Column("author_id", sa.BigInteger(), nullable=False),
        sa.Column("body", sa.Text(length=5000), nullable=False),
        sa.Column("is_question", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(
            ["ticket_id"], ["tickets.id"], name="fk_ticket_comment_ticket"
        ),
        sa.ForeignKeyConstraint(
            ["author_id"], ["users.id"], name="fk_ticket_comment_author"
        ),
        **MYSQL_KWARGS,
    )
    op.create_index(
        "ix_ticket_comments_ticket_id", "ticket_comments", ["ticket_id"]
    )
    op.create_index(
        "ix_ticket_comments_ticket_created",
        "ticket_comments",
        ["ticket_id", "created_at", "id"],
    )
    op.create_index(
        "ix_ticket_comments_author_id", "ticket_comments", ["author_id"]
    )

    op.create_table(
        "notifications",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("recipient_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "type",
            sa.Enum("comment", "question", name="notificationtype", length=20),
            nullable=False,
        ),
        sa.Column("message", sa.String(length=200), nullable=False),
        sa.Column("ticket_id", sa.BigInteger(), nullable=False),
        sa.Column("comment_id", sa.BigInteger(), nullable=True),
        sa.Column("is_read", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(
            ["recipient_id"], ["users.id"], name="fk_notification_recipient"
        ),
        sa.ForeignKeyConstraint(
            ["ticket_id"], ["tickets.id"], name="fk_notification_ticket"
        ),
        sa.ForeignKeyConstraint(
            ["comment_id"], ["ticket_comments.id"], name="fk_notification_comment"
        ),
        **MYSQL_KWARGS,
    )
    op.create_index(
        "ix_notifications_recipient_unread",
        "notifications",
        ["recipient_id", "is_read"],
    )
    op.create_index(
        "ix_notifications_recipient_created",
        "notifications",
        ["recipient_id", "created_at", "id"],
    )
    op.create_index("ix_notifications_ticket_id", "notifications", ["ticket_id"])

    op.alter_column(
        "ticket_history",
        "event_type",
        existing_type=history_event_type_004,
        type_=history_event_type_006,
        existing_nullable=False,
    )


def downgrade() -> None:
    op.alter_column(
        "ticket_history",
        "event_type",
        existing_type=history_event_type_006,
        type_=history_event_type_004,
        existing_nullable=False,
    )
    # Indexes are dropped with their tables (MySQL refuses to drop an index
    # that an in-place FK constraint still relies on).
    op.drop_table("notifications")
    op.drop_table("ticket_comments")
