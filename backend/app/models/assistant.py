"""Assistant conversation models (feature 013 — data-model.md).

`AssistantMessage` rows ARE the user's ongoing conversation (one thread per
user, research D4); `AssistantPendingAction` is the "currently awaiting
confirmation" store for drafted mutations (research D2/D6). Neither table
ever carries audit data — assistant-performed writes go through the existing
services, so audit lives in ticket_history/comments exactly as for UI
actions (FR-004).
"""

import enum
from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Text,
    func,
)
from sqlalchemy.dialects.mysql import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class AssistantMessageRole(str, enum.Enum):
    user = "user"
    assistant = "assistant"


class AssistantActionKind(str, enum.Enum):
    create_ticket = "create_ticket"
    add_comment = "add_comment"


class AssistantActionStatus(str, enum.Enum):
    pending = "pending"
    confirmed = "confirmed"
    voided = "voided"


class AssistantMessage(Base):
    __tablename__ = "assistant_messages"
    __table_args__: Any = (
        Index("ix_assistant_messages_user_created", "user_id", "created_at", "id"),
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", name="fk_assistant_message_user"),
        nullable=False,
    )
    role: Mapped[AssistantMessageRole] = mapped_column(
        Enum(AssistantMessageRole, native_enum=True, length=20), nullable=False
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )

    user = relationship("User", foreign_keys=[user_id], lazy="selectin")


class AssistantPendingAction(Base):
    __tablename__ = "assistant_pending_actions"
    __table_args__: Any = (
        # At most one live (pending) action per user — enforced by the
        # service layer when superseding (research D6); the index keeps the
        # per-user lookup cheap.
        Index("ix_assistant_pending_user", "user_id"),
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", name="fk_assistant_pending_user"),
        nullable=False,
    )
    kind: Mapped[AssistantActionKind] = mapped_column(
        Enum(AssistantActionKind, native_enum=True, length=30), nullable=False
    )
    # Typed draft — validated against TicketDraftPayload/CommentDraftPayload
    # at creation time (data-model.md).
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    status: Mapped[AssistantActionStatus] = mapped_column(
        Enum(AssistantActionStatus, native_enum=True, length=20),
        nullable=False,
        default=AssistantActionStatus.pending,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )

    user = relationship("User", foreign_keys=[user_id], lazy="selectin")
