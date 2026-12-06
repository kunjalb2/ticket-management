"""User skill profiles and audit history (feature 007 — data-model.md).

Creates `user_history` table for immutable audit trail and sets default 0
on `skill_profiles.years_experience`.

Revision ID: 0005
Revises: 0004
Create Date: 2026-11-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

MYSQL_KWARGS = {
    "mysql_engine": "InnoDB",
    "mysql_charset": "utf8mb4",
    "mysql_collate": "utf8mb4_unicode_ci",
}


def upgrade() -> None:
    op.create_table(
        "user_history",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("actor_id", sa.BigInteger(), nullable=False),
        sa.Column("event_type", sa.String(length=50), nullable=False),
        sa.Column("detail", sa.JSON(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_user_history_user"
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"], ["users.id"], name="fk_user_history_actor"
        ),
        **MYSQL_KWARGS,
    )
    op.create_index("ix_user_history_user_id", "user_history", ["user_id"])
    op.create_index("ix_user_history_actor_id", "user_history", ["actor_id"])
    op.create_index("ix_user_history_created_at", "user_history", ["created_at"])

    # Provide server default 0 for years_experience on skill_profiles
    op.alter_column(
        "skill_profiles",
        "years_experience",
        existing_type=sa.SmallInteger(),
        nullable=False,
        server_default="0",
    )


def downgrade() -> None:
    op.alter_column(
        "skill_profiles",
        "years_experience",
        existing_type=sa.SmallInteger(),
        nullable=False,
        server_default=None,
    )
    op.drop_index("ix_user_history_created_at", table_name="user_history")
    op.drop_index("ix_user_history_actor_id", table_name="user_history")
    op.drop_index("ix_user_history_user_id", table_name="user_history")
    op.drop_table("user_history")
