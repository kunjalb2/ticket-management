"""TicketHistory model — append-only audit log (data-model.md, research D2).

No `updated_at`: a history row is immutable the moment it is written, and no
service code path ever updates or deletes one (FR-022).
"""

import enum
from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    DateTime,
    JSON,
    Enum,
    ForeignKey,
    Index,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.ticket import TicketStatus, ticket_status_enum


class HistoryEventType(str, enum.Enum):
    created = "created"
    approved = "approved"
    rejected = "rejected"
    assigned = "assigned"
    reassigned = "reassigned"
    status_changed = "status_changed"
    # Feature 008 — a comment was posted on the ticket (research D4).
    commented = "commented"
    # Feature 004 — AI events have no human actor (data-model.md).
    ai_assigned = "ai_assigned"
    ai_fallback = "ai_fallback"
    # Feature 016 — governed priority escalation (D8); the human leader is
    # the actor. Value order matches migration 0010's ENUM list exactly.
    priority_changed = "priority_changed"


class TicketHistory(Base):
    __tablename__ = "ticket_history"
    # Any: Base types this as dict, but indexes require the tuple form.
    __table_args__: Any = (
        Index("ix_ticket_history_ticket_id", "ticket_id"),
        Index("ix_ticket_history_created_at_id", "created_at", "id"),
        # Overrides Base.__table_args__ (indexes are a tuple here), so the
        # engine/charset must be restated (server default is MyISAM).
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    ticket_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("tickets.id", name="fk_ticket_history_ticket"), nullable=False
    )
    event_type: Mapped[HistoryEventType] = mapped_column(
        Enum(HistoryEventType, native_enum=True, length=20), nullable=False
    )
    # Nullable since feature 004: AI events (ai_assigned/ai_fallback) are
    # written with no human actor; every pre-004 row keeps its actor.
    actor_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", name="fk_ticket_history_actor"), nullable=True
    )
    from_status: Mapped[TicketStatus | None] = mapped_column(
        ticket_status_enum, nullable=True
    )
    to_status: Mapped[TicketStatus | None] = mapped_column(
        ticket_status_enum, nullable=True
    )
    previous_assignee_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", name="fk_ticket_history_prev_assignee"),
        nullable=True,
    )
    new_assignee_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", name="fk_ticket_history_new_assignee"),
        nullable=True,
    )
    reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    # Feature 004: typed AiRecommendationDetail / AiFallbackDetail payload,
    # serialized/deserialized through the Pydantic schemas at the edge.
    detail: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )

    actor = relationship("User", foreign_keys=[actor_id], lazy="selectin")
    previous_assignee = relationship(
        "User", foreign_keys=[previous_assignee_id], lazy="selectin"
    )
    new_assignee = relationship(
        "User", foreign_keys=[new_assignee_id], lazy="selectin"
    )
