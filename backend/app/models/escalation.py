"""Escalation risk record models (feature 016, data-model.md).

Two append-only tables — neither ever modifies a ticket by itself:

- `EscalationDismissal` — who dismissed which flag against which
  ticket/reason/condition fingerprint, and when (US3, FR-009/FR-010).
- `EscalationDecisionRecord` — the immutable audit row for an applied
  escalation: recommendation + evaluation provenance + final value (US2,
  FR-007, Constitution Principle VII).

No `updated_at` on either: insert-only by design, no update/delete path
exists anywhere (same posture as `triage_suggestion_outcomes`).
"""

import enum
from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Index,
    String,
    func,
)
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.ticket import TicketPriority


class RiskReason(str, enum.Enum):
    staleness = "staleness"
    unanswered_question = "unanswered_question"


class EvaluationLayer(str, enum.Enum):
    ai_enriched = "ai_enriched"
    rule_based = "rule_based"


# Shared native ENUM types — declared once here so the migration and the
# models agree on the same MySQL types (names match migration 0010 exactly).
risk_reason_enum = SAEnum(
    RiskReason, name="escalationriskreason", native_enum=True, length=20
)
evaluation_layer_enum = SAEnum(
    EvaluationLayer, name="escalationevaluationlayer", native_enum=True, length=20
)


class EscalationDismissal(Base):
    __tablename__ = "escalation_dismissals"
    __table_args__: Any = (
        # The suppression lookup (data-model.md): (ticket, reason, occurrence).
        Index(
            "ix_escalation_dismissals_lookup",
            "ticket_id",
            "risk_reason",
            "condition_fingerprint",
        ),
        Index("ix_escalation_dismissals_ticket_id", "ticket_id"),
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    ticket_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("tickets.id", name="fk_escalation_dismissal_ticket"),
        nullable=False,
    )
    risk_reason: Mapped[RiskReason] = mapped_column(risk_reason_enum, nullable=False)
    # Server-derived occurrence id (research D9): the unanswered question
    # comment's id, or the `entered_status_at` ISO timestamp.
    condition_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    dismissed_by: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", name="fk_escalation_dismissal_user"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )


class EscalationDecisionRecord(Base):
    __tablename__ = "escalation_decision_records"
    __table_args__: Any = (
        Index("ix_escalation_decision_records_ticket_id", "ticket_id"),
        Index("ix_escalation_decision_records_acted_by", "acted_by"),
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    ticket_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("tickets.id", name="fk_escalation_decision_ticket"),
        nullable=False,
    )
    # Original recommendation (FR-007) — recorded exactly as the human
    # confirmed it (validated echo, research D10).
    risk_reason: Mapped[RiskReason] = mapped_column(risk_reason_enum, nullable=False)
    suggested_priority: Mapped[TicketPriority] = mapped_column(
        SAEnum(TicketPriority, native_enum=True, length=10), nullable=False
    )
    rationale: Mapped[str | None] = mapped_column(String(500), nullable=True)
    # Which evaluation produced the recommendation (provenance, FR-007).
    evaluation_layer: Mapped[EvaluationLayer] = mapped_column(
        evaluation_layer_enum, nullable=False
    )
    # Provider model snapshot when `ai_enriched`, else NULL — mirrors
    # `triage_suggestion_outcomes.model`.
    model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # Final applied value, read from the locked ticket inside the
    # transaction (never trusted from the client).
    final_priority: Mapped[TicketPriority] = mapped_column(
        SAEnum(TicketPriority, native_enum=True, length=10), nullable=False
    )
    # The human decision-maker (FR-006/FR-007).
    acted_by: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", name="fk_escalation_decision_user"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )
