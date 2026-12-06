"""SkillProfile — User skills and experience profile (data-model.md)."""

from typing import Any

from sqlalchemy import BigInteger, ForeignKey, JSON, SmallInteger, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin
from app.models.user import User


class SkillProfile(TimestampMixin, Base):
    __tablename__ = "skill_profiles"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", name="fk_skill_profiles_user"),
        nullable=False,
        unique=True,
    )
    skills: Mapped[list[Any]] = mapped_column(JSON, nullable=False)
    years_experience: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    bio: Mapped[str] = mapped_column(Text(5000), nullable=False, default="")

    user: Mapped[User] = relationship(User, lazy="selectin")
