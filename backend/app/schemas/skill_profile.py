"""Skill profile schemas (feature 007 — data-model.md, contracts/api.md)."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

ProficiencyLevel = Literal["Beginner", "Intermediate", "Expert"]


class SkillItem(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    proficiency: ProficiencyLevel | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Skill tag name cannot be empty")
        if len(cleaned) > 50:
            raise ValueError("Skill tag name must not exceed 50 characters")
        return cleaned


class SkillProfileIn(BaseModel):
    skills: list[SkillItem] = Field(default_factory=list, max_length=50)
    years_experience: int = Field(default=0, ge=0, le=50)
    bio: str = Field(default="", max_length=5000)

    @field_validator("skills", mode="before")
    @classmethod
    def validate_skills(cls, v: Any) -> list[dict[str, Any] | SkillItem]:
        if not v:
            return []
        normalized: list[dict[str, Any] | SkillItem] = []
        seen: set[str] = set()

        for item in v:
            if isinstance(item, str):
                name = item.strip()
                if not name:
                    continue
                skill_dict = {"name": name, "proficiency": None}
                key = name.lower()
                if key in seen:
                    raise ValueError(f"Duplicate skill tag: '{name}' is already added")
                seen.add(key)
                normalized.append(skill_dict)
            elif isinstance(item, dict):
                name = str(item.get("name", "")).strip()
                if not name:
                    continue
                key = name.lower()
                if key in seen:
                    raise ValueError(f"Duplicate skill tag: '{name}' is already added")
                seen.add(key)
                normalized.append(item)
            elif isinstance(item, SkillItem):
                key = item.name.lower()
                if key in seen:
                    raise ValueError(f"Duplicate skill tag: '{item.name}' is already added")
                seen.add(key)
                normalized.append(item)

        return normalized


class SkillProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: int | None = None
    skills: list[SkillItem] = Field(default_factory=list)
    years_experience: int = 0
    bio: str = ""
    updated_at: datetime | None = None

    @field_validator("skills", mode="before")
    @classmethod
    def coerce_skills(cls, v: Any) -> list[SkillItem]:
        if not v:
            return []
        out: list[SkillItem] = []
        for item in v:
            if isinstance(item, str):
                out.append(SkillItem(name=item.strip(), proficiency=None))
            elif isinstance(item, dict):
                out.append(SkillItem.model_validate(item))
            elif isinstance(item, SkillItem):
                out.append(item)
        return out
