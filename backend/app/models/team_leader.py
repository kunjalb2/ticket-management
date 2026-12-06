"""TeamLeader junction — many-to-many leadership (clarified 2026-10-30).

A team has 0..n leaders; a leader may lead 0..n teams; independent of
membership (FR-004, FR-005). Composite PK prevents duplicate assignment.
"""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class TeamLeader(Base):
    __tablename__ = "team_leaders"

    team_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("teams.id", name="fk_team_leaders_team"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", name="fk_team_leaders_user"), primary_key=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )
