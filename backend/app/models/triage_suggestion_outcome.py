"""Triage suggestion outcome model — data-model.md (feature 015).

Immutable audit record tying one displayed AI triage recommendation to one
created ticket (FR-009, Constitution Principle VII). Insert-only by design:
no update/delete endpoint or service function exists (research D10)."""

from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, String, func
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.ticket import TicketPriority


class TriageSuggestionOutcome(Base):
    __tablename__ = "triage_suggestion_outcomes"
    # Any: Base types this as dict, but the table kwargs require the dict form
    # (engine/charset restated — server default is MyISAM).
    __table_args__: Any = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    # Exactly one outcome per ticket (unique FK); categories/tickets are never
    # row-deleted, so the references survive indefinitely.
    ticket_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(
            "tickets.id", name="fk_triage_outcome_ticket", ondelete="CASCADE"
        ),
        nullable=False,
        unique=True,
    )
    # The human decision: did the user click Apply before submitting?
    applied: Mapped[bool] = mapped_column(Boolean, nullable=False)
    # Suggested parts — each independently optional (FR-002); the category
    # id is set only when the proposed name matched an active category.
    suggested_category_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("categories.id", name="fk_triage_outcome_category"),
        nullable=True,
    )
    # Snapshot of the matched name at suggestion time — the insights
    # breakdown survives category renames (research D8).
    suggested_category_name: Mapped[str | None] = mapped_column(
        String(80), nullable=True
    )
    suggested_priority: Mapped[TicketPriority | None] = mapped_column(
        SAEnum(TicketPriority, native_enum=True, length=10),
        nullable=True,
    )
    suggested_summary: Mapped[str | None] = mapped_column(String(300), nullable=True)
    suggested_rationale: Mapped[str | None] = mapped_column(String(500), nullable=True)
    # Snapshot of settings.openai_model (Principle VII: recommendation version).
    model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )

    ticket = relationship("Ticket", back_populates="triage_outcome", lazy="selectin")
    suggested_category = relationship("Category", lazy="selectin")
