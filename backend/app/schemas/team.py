"""Pydantic v2 schemas for teams (contracts/api.md)."""

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.user import UserSummary


class TeamCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=500)


class TeamUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=500)


class LeaderAssign(BaseModel):
    user_id: int


class TeamOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    is_active: bool
    leaders: list[UserSummary]
    member_count: int


class LedTeam(BaseModel):
    """Team reference in the leader's led-teams list."""

    id: int
    name: str
