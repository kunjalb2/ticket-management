"""Pydantic v2 schemas for users and members (contracts/api.md).

Passwords are accepted only on create/reset and NEVER appear in any
response schema (FR-019).
"""

import re
from enum import Enum

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.models.base import UserRole

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class TeamSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class UserSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str


class UserPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    role: UserRole
    team: TeamSummary | None
    is_active: bool
    skills: list[str] = Field(default_factory=list)


class MemberPublic(BaseModel):
    """Roster entry — deliberately narrower than UserPublic."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    role: UserRole


class RoleName(str, Enum):
    super_admin = UserRole.super_admin.value
    team_leader = UserRole.team_leader.value
    team_member = UserRole.team_member.value


class UserCreate(BaseModel):
    full_name: str = Field(min_length=1, max_length=120)
    email: str
    password: str = Field(min_length=10, max_length=128)
    role: RoleName
    team_id: int | None = None

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        v = v.strip().lower()
        if not EMAIL_RE.match(v):
            raise ValueError("must be a valid email address")
        return v

    @model_validator(mode="after")
    def check_role_team(self) -> "UserCreate":
        if self.role == RoleName.super_admin and self.team_id is not None:
            raise ValueError("super_admin must not be assigned to a team (FR-009)")
        if self.role != RoleName.super_admin and self.team_id is None:
            raise ValueError("team_id is required for team_leader and team_member")
        return self


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    email: str | None = None
    role: RoleName | None = None
    team_id: int | None = None
    is_active: bool | None = None

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str | None) -> str | None:
        if v is None:
            return v
        v = v.strip().lower()
        if not EMAIL_RE.match(v):
            raise ValueError("must be a valid email address")
        return v


class PasswordReset(BaseModel):
    new_password: str = Field(min_length=10, max_length=128)
