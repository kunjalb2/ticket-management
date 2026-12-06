"""Notification model (feature 008 — data-model.md).

One recipient-facing record of a comment event concerning them. Written in
the same transaction as the comment that caused it (research D2); the only
mutation any code path performs is `is_read` false → true by the owning
recipient (FR-024).
"""

import enum
from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class NotificationType(str, enum.Enum):
    comment = "comment"
    question = "question"
    # Feature 009 — status changes notify the other ticket participant
    # (research D5); comment_id stays NULL for these rows.
    status_changed = "status_changed"


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__: Any = (
        Index("ix_notifications_recipient_unread", "recipient_id", "is_read"),
        Index("ix_notifications_recipient_created", "recipient_id", "created_at", "id"),
        Index("ix_notifications_ticket_id", "ticket_id"),
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    recipient_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", name="fk_notification_recipient"),
        nullable=False,
    )
    type: Mapped[NotificationType] = mapped_column(
        Enum(NotificationType, native_enum=True, length=20), nullable=False
    )
    # Rendered at write time (research D3) — reads never template.
    message: Mapped[str] = mapped_column(String(200), nullable=False)
    ticket_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("tickets.id", name="fk_notification_ticket"),
        nullable=False,
    )
    # Source comment; nullable only because a future non-comment source may
    # reuse the table (data-model.md).
    comment_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("ticket_comments.id", name="fk_notification_comment"),
        nullable=True,
    )
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )

    recipient = relationship("User", foreign_keys=[recipient_id], lazy="selectin")
    ticket = relationship("Ticket", lazy="selectin")
