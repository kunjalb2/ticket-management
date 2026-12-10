"""assistant conversation tables (feature 013)

Revision ID: 0008_assistant
Revises: 0007_notif_status
Create Date: 2026-12-10

Creates `assistant_messages` (one ongoing conversation per user, research D4)
and `assistant_pending_actions` (drafted mutations awaiting explicit user
confirmation, research D2/D6). No existing table is modified.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision: str = "0008"
down_revision: Union[str, None] = "0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _message_role() -> sa.Enum:
    return sa.Enum("user", "assistant", name="assistantmessagerole", length=20)


def _action_kind() -> sa.Enum:
    return sa.Enum(
        "create_ticket", "add_comment", name="assistantactionkind", length=30
    )


def _action_status() -> sa.Enum:
    return sa.Enum(
        "pending", "confirmed", "voided", name="assistantactionstatus", length=20
    )


def upgrade() -> None:
    op.create_table(
        "assistant_messages",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "user_id",
            sa.BigInteger,
            sa.ForeignKey("users.id", name="fk_assistant_message_user"),
            nullable=False,
        ),
        sa.Column("role", _message_role(), nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column(
            "created_at", sa.DateTime, server_default=sa.func.now(), nullable=False
        ),
        sa.Index(
            "ix_assistant_messages_user_created", "user_id", "created_at", "id"
        ),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
    )
    op.create_table(
        "assistant_pending_actions",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "user_id",
            sa.BigInteger,
            sa.ForeignKey("users.id", name="fk_assistant_pending_user"),
            nullable=False,
        ),
        sa.Column("kind", _action_kind(), nullable=False),
        sa.Column("payload", mysql.JSON, nullable=False),
        sa.Column("status", _action_status(), nullable=False, server_default="pending"),
        sa.Column(
            "created_at", sa.DateTime, server_default=sa.func.now(), nullable=False
        ),
        sa.Index("ix_assistant_pending_user", "user_id"),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
    )


def downgrade() -> None:
    op.drop_table("assistant_pending_actions")
    op.drop_table("assistant_messages")
    sa.Enum(name="assistantactionstatus").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="assistantactionkind").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="assistantmessagerole").drop(op.get_bind(), checkfirst=True)
