"""TicketComment model (feature 008 — data-model.md).

Immutable by design: no `updated_at`, and no service code path ever updates
or deletes a comment (FR-009) — the audit thread is append-only.
"""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class TicketComment(Base):
    __tablename__ = "ticket_comments"
    # Any: Base types this as dict, but indexes require the tuple form.
    __table_args__: Any = (
        Index("ix_ticket_comments_ticket_id", "ticket_id"),
        # The only read shape: the chronological thread (research D9).
        Index("ix_ticket_comments_ticket_created", "ticket_id", "created_at", "id"),
        Index("ix_ticket_comments_author_id", "author_id"),
        # Overrides Base.__table_args__ (indexes are a tuple here), so the
        # engine/charset must be restated (server default is MyISAM).
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    ticket_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("tickets.id", name="fk_ticket_comment_ticket"),
        nullable=False,
    )
    author_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", name="fk_ticket_comment_author"),
        nullable=False,
    )
    # Trimmed, non-blank at the schema edge (schemas/comment.py, FR-007/FR-008).
    body: Mapped[str] = mapped_column(Text(5000), nullable=False)
    is_question: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )

    # selectin: CommentOut.author (ActorSummary) must serialize without
    # lazy-load-in-async traps — mirrors TicketHistory.actor.
    author = relationship("User", lazy="selectin")
