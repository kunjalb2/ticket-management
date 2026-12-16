"""Ticket model — data-model.md (feature 003)."""

import enum
from typing import Any

from sqlalchemy import BigInteger, Enum, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin


class TicketStatus(str, enum.Enum):
    open = "open"
    pending_approval = "pending_approval"
    in_progress = "in_progress"
    on_hold = "on_hold"
    done = "done"
    rejected = "rejected"


class TicketPriority(str, enum.Enum):
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


# Shared native ENUM type — reused by ticket_history.from_status/to_status so
# MySQL sees one `ticketstatus` type, not conflicting duplicates.
ticket_status_enum = Enum(TicketStatus, native_enum=True, length=20)


class Ticket(TimestampMixin, Base):
    __tablename__ = "tickets"
    # Any: Base types this as dict, but indexes require the tuple form.
    __table_args__: Any = (
        Index("ix_tickets_status", "status"),
        Index("ix_tickets_assigned_to", "assigned_to"),
        Index("ix_tickets_created_by", "created_by"),
        Index("ix_tickets_category_id", "category_id"),
        # Overrides Base.__table_args__ (indexes are a tuple here), so the
        # engine/charset must be restated (server default is MyISAM).
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    # Category rows are never deleted (002), so the reference survives
    # deactivation indefinitely — only *creation* validates the active flag.
    category_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("categories.id", name="fk_tickets_category"), nullable=False
    )
    description: Mapped[str] = mapped_column(String(2000), nullable=False)
    priority: Mapped[TicketPriority] = mapped_column(
        Enum(TicketPriority, native_enum=True, length=10), nullable=False
    )
    status: Mapped[TicketStatus] = mapped_column(
        ticket_status_enum, nullable=False
    )
    created_by: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", name="fk_tickets_created_by"), nullable=False
    )
    assigned_to: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", name="fk_tickets_assigned_to"), nullable=True
    )
    # Set only through the reject operation (FR-007); visible to the creator.
    rejection_reason: Mapped[str | None] = mapped_column(
        String(500), nullable=True
    )

    category = relationship("Category", lazy="selectin")
    creator = relationship(
        "User", foreign_keys=[created_by], lazy="selectin"
    )
    assignee = relationship(
        "User", foreign_keys=[assigned_to], lazy="selectin"
    )
    # Feature 015: at most one immutable triage-suggestion audit row per
    # ticket (unique FK); selectin keeps it a single batched extra query.
    triage_outcome = relationship(
        "TriageSuggestionOutcome",
        back_populates="ticket",
        lazy="selectin",
        uselist=False,
    )
