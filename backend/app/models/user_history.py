"""UserHistory model — append-only audit log for user changes (data-model.md)."""

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, JSON, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.user import User


class UserHistory(Base):
    __tablename__ = "user_history"
    # Any: Base types this as dict, but indexes require the tuple form.
    __table_args__: Any = (
        Index("ix_user_history_user_id", "user_id"),
        Index("ix_user_history_actor_id", "actor_id"),
        Index("ix_user_history_created_at", "created_at"),
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", name="fk_user_history_user"), nullable=False
    )
    actor_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", name="fk_user_history_actor"), nullable=False
    )
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    detail: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )

    user: Mapped["User"] = relationship("User", foreign_keys=[user_id], lazy="selectin")
    actor: Mapped["User"] = relationship("User", foreign_keys=[actor_id], lazy="selectin")
