"""User model — data-model.md."""

from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, Enum, ForeignKey, String, inspect
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UserRole

if TYPE_CHECKING:
    from app.models.skill_profile import SkillProfile
    from app.models.team import Team


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    # argon2id hash (research D2) — never serialized into any response (FR-019).
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, native_enum=True, length=20), nullable=False
    )
    # Required for leader/member, null for super_admin (FR-009).
    team_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("teams.id", name="fk_users_team"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    team: Mapped["Team | None"] = relationship(
        "Team", foreign_keys=[team_id], lazy="selectin"
    )
    led_teams: Mapped[list["Team"]] = relationship(
        "Team", secondary="team_leaders", lazy="selectin", viewonly=True
    )
    skill_profile: Mapped["SkillProfile | None"] = relationship(
        "SkillProfile",
        foreign_keys="SkillProfile.user_id",
        lazy="selectin",
        uselist=False,
        viewonly=True,
    )

    @property
    def skills(self) -> list[str]:
        # Guard against triggering lazy I/O outside greenlet if skill_profile is not loaded
        state = inspect(self)
        if "skill_profile" not in state.dict:
            return []
        profile = self.skill_profile
        if profile is None or not profile.skills:
            return []
        tags: list[str] = []
        for s in profile.skills:
            if isinstance(s, dict):
                name = str(s.get("name", "")).strip()
                if name:
                    tags.append(name)
            elif isinstance(s, str):
                cleaned = s.strip()
                if cleaned:
                    tags.append(cleaned)
        return tags
