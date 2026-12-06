"""Pydantic v2 schemas for issue categories (contracts/api.md, feature 002).

Names are trimmed at the edge so no stored value ever carries surrounding
whitespace — uniqueness is then case-insensitive via the DB collation plus
the service-level check (research D2). CategoryUpdate keeps needs_approval
as `bool | None`: None (field absent) means unchanged, explicit False sets
false — the two are never conflated (FR-007, research D3).
"""

from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_NAME = 80
MAX_DESCRIPTION = 500


class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=MAX_NAME)
    description: str | None = Field(default=None, max_length=MAX_DESCRIPTION)
    needs_approval: bool = False

    @field_validator("name")
    @classmethod
    def _trim_name(cls, value: str) -> str:
        trimmed = value.strip()
        if not trimmed:
            raise ValueError("name must not be blank")
        return trimmed


class CategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=MAX_NAME)
    description: str | None = Field(default=None, max_length=MAX_DESCRIPTION)
    needs_approval: bool | None = None

    @field_validator("name")
    @classmethod
    def _trim_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        trimmed = value.strip()
        if not trimmed:
            raise ValueError("name must not be blank")
        return trimmed


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    needs_approval: bool
    is_active: bool
