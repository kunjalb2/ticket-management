"""Status-change notification type (feature 009 — data-model.md).

Additively extends the native `notifications.type` ENUM with
`status_changed` (research D5). No new tables, no new columns, no data
migration — notifications exist only from launch.

Downgrade policy: the enum restores the 008 value set verbatim. MySQL fails
the ALTER if `status_changed` rows still exist — acceptable: downgrade
assumes the feature's rows are gone, matching how enum extensions are
reversed elsewhere (0004/0006).

Revision ID: 0007
Revises: 0006
Create Date: 2026-11-11
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# The 008 value set — restored verbatim on downgrade (same pattern as 0004/0006).
notification_type_006 = sa.Enum(
    "comment",
    "question",
    name="notificationtype",
    length=20,
)

# Additive: `status_changed` joins the 008 set (native MySQL ENUM(20)).
notification_type_007 = sa.Enum(
    "comment",
    "question",
    "status_changed",
    name="notificationtype",
    length=20,
)


def upgrade() -> None:
    op.alter_column(
        "notifications",
        "type",
        existing_type=notification_type_006,
        type_=notification_type_007,
        existing_nullable=False,
    )


def downgrade() -> None:
    op.alter_column(
        "notifications",
        "type",
        existing_type=notification_type_007,
        type_=notification_type_006,
        existing_nullable=False,
    )
