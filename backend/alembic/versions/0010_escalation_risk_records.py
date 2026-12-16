"""escalation risk records (feature 016)

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-16

Creates the two append-only escalation tables (data-model.md):
- `escalation_dismissals` — who dismissed which flag against which
  ticket/reason/condition fingerprint (US3, FR-009/FR-010);
- `escalation_decision_records` — the immutable audit row for an applied
  escalation: recommendation + evaluation provenance + final value (US2,
  FR-007, Constitution Principle VII).

Also additively widens the native `ticket_history.event_type` ENUM with
`priority_changed` (16 chars, fits the 20-char width; precedent migration
`0007_notification_status_changed_type.py`).

Downgrade policy: drops both tables and restores the 0009 event-type value
set verbatim. MySQL fails the ALTER if `priority_changed` history rows still
exist — acceptable: downgrade assumes the feature's rows are gone, matching
how enum extensions are reversed elsewhere (0004/0006/0007).
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0010"
down_revision: Union[str, None] = "0009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _priority_enum() -> sa.Enum:
    # Reuse the existing native ticketpriority type — same mechanism as
    # migrations 0003/0009 (one MySQL enum type, not conflicting duplicates).
    return sa.Enum(
        "low", "medium", "high", "critical", name="ticketpriority", length=10
    )


def _risk_reason_enum() -> sa.Enum:
    return sa.Enum(
        "staleness", "unanswered_question", name="escalationriskreason",
        length=20,
    )


def _evaluation_layer_enum() -> sa.Enum:
    return sa.Enum(
        "ai_enriched", "rule_based", name="escalationevaluationlayer",
        length=20,
    )


# 0009 value set — restored verbatim on downgrade (0007 pattern).
event_type_0009 = sa.Enum(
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

# Additive: `priority_changed` joins the 0009 set (native MySQL ENUM(20)).
event_type_0010 = sa.Enum(
    "created",
    "approved",
    "rejected",
    "assigned",
    "reassigned",
    "status_changed",
    "commented",
    "ai_assigned",
    "ai_fallback",
    "priority_changed",
    name="historyeventtype",
    length=20,
)


def upgrade() -> None:
    risk_reason = _risk_reason_enum()
    evaluation_layer = _evaluation_layer_enum()
    priority = _priority_enum()

    op.create_table(
        "escalation_dismissals",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "ticket_id",
            sa.BigInteger,
            sa.ForeignKey(
                "tickets.id", name="fk_escalation_dismissal_ticket"
            ),
            nullable=False,
        ),
        sa.Column("risk_reason", risk_reason, nullable=False),
        sa.Column("condition_fingerprint", sa.String(64), nullable=False),
        sa.Column(
            "dismissed_by",
            sa.BigInteger,
            sa.ForeignKey("users.id", name="fk_escalation_dismissal_user"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime,
            server_default=sa.func.now(),
            nullable=False,
        ),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
    )
    # The suppression lookup (data-model.md): one dismissal per condition
    # occurrence — composite index exactly as specified.
    op.create_index(
        "ix_escalation_dismissals_lookup",
        "escalation_dismissals",
        ["ticket_id", "risk_reason", "condition_fingerprint"],
    )
    op.create_index(
        "ix_escalation_dismissals_ticket_id",
        "escalation_dismissals",
        ["ticket_id"],
    )

    op.create_table(
        "escalation_decision_records",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "ticket_id",
            sa.BigInteger,
            sa.ForeignKey(
                "tickets.id", name="fk_escalation_decision_ticket"
            ),
            nullable=False,
        ),
        sa.Column("risk_reason", risk_reason, nullable=False),
        sa.Column("suggested_priority", priority, nullable=False),
        sa.Column("rationale", sa.String(500), nullable=True),
        sa.Column("evaluation_layer", evaluation_layer, nullable=False),
        sa.Column("model", sa.String(100), nullable=True),
        sa.Column("final_priority", priority, nullable=False),
        sa.Column(
            "acted_by",
            sa.BigInteger,
            sa.ForeignKey("users.id", name="fk_escalation_decision_user"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime,
            server_default=sa.func.now(),
            nullable=False,
        ),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
    )
    op.create_index(
        "ix_escalation_decision_records_ticket_id",
        "escalation_decision_records",
        ["ticket_id"],
    )
    op.create_index(
        "ix_escalation_decision_records_acted_by",
        "escalation_decision_records",
        ["acted_by"],
    )

    op.alter_column(
        "ticket_history",
        "event_type",
        existing_type=event_type_0009,
        type_=event_type_0010,
        existing_nullable=False,
    )


def downgrade() -> None:
    op.alter_column(
        "ticket_history",
        "event_type",
        existing_type=event_type_0010,
        type_=event_type_0009,
        existing_nullable=False,
    )
    # Table drops take their indexes with them — explicit index drops first
    # would trip MySQL 1553 (the FK constraints need those indexes until the
    # tables themselves are dropped).
    op.drop_table("escalation_decision_records")
    op.drop_table("escalation_dismissals")
