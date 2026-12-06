"""Category model — data-model.md (feature 002)."""

from sqlalchemy import BigInteger, Boolean, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import TimestampMixin


class Category(TimestampMixin, Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    # Unique across active AND deactivated rows (FR-004/FR-010) — names are
    # reserved forever; trimmed at the schema edge, case-insensitive via the
    # MySQL default collation (same mechanism as teams.name).
    name: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    # The ticket workflow's routing flag (FR-005/FR-006); defaults to false.
    needs_approval: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    # Soft deactivation — rows are never deleted so historical references
    # survive indefinitely (FR-008, research D1).
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
