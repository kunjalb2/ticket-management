"""Unit tests for SkillProfile schemas, validation, and audit helper (feature 007)."""

import pytest
from pydantic import ValidationError

from app.models.base import UserRole
from app.models.skill_profile import SkillProfile
from app.models.user import User
from app.schemas.skill_profile import SkillItem, SkillProfileIn, SkillProfileOut
from app.services.skill_profile_service import record_profile_history


def test_skill_item_validation() -> None:
    item = SkillItem(name="  Python  ", proficiency="Expert")
    assert item.name == "Python"
    assert item.proficiency == "Expert"

    # Empty name fails
    with pytest.raises(ValidationError):
        SkillItem(name="   ")

    # Name > 50 characters fails
    with pytest.raises(ValidationError):
        SkillItem(name="a" * 51)


def test_skill_profile_in_rejects_case_insensitive_duplicates() -> None:
    # Exact duplicate
    with pytest.raises(ValidationError) as exc:
        SkillProfileIn(skills=[{"name": "Python"}, {"name": "Python"}])
    assert "Duplicate skill tag" in str(exc.value)

    # Case-insensitive duplicate
    with pytest.raises(ValidationError) as exc2:
        SkillProfileIn(
            skills=[
                {"name": "Docker", "proficiency": "Intermediate"},
                {"name": "docker", "proficiency": "Expert"},
            ]
        )
    assert "Duplicate skill tag: 'docker' is already added" in str(exc2.value)


def test_skill_profile_in_allows_empty_profile() -> None:
    data = SkillProfileIn(skills=[], years_experience=0, bio="")
    assert len(data.skills) == 0
    assert data.years_experience == 0
    assert data.bio == ""


def test_skill_profile_in_accepts_plain_strings_for_backward_compatibility() -> None:
    data = SkillProfileIn(skills=["PHP", "Java"])
    assert len(data.skills) == 2
    assert data.skills[0].name == "PHP"
    assert data.skills[0].proficiency is None
    assert data.skills[1].name == "Java"


def test_skill_profile_out_polymorphic_coercion() -> None:
    # Legacy data stored as plain strings in DB JSON
    out = SkillProfileOut(
        user_id=1,
        skills=["Linux", "PostgreSQL"],
        years_experience=3,
        bio="Legacy bio",
    )
    assert len(out.skills) == 2
    assert out.skills[0].name == "Linux"
    assert out.skills[0].proficiency is None
    assert out.skills[1].name == "PostgreSQL"

    # Structured data
    out2 = SkillProfileOut(
        user_id=1,
        skills=[{"name": "React", "proficiency": "Expert"}],
        years_experience=5,
        bio="Modern bio",
    )
    assert out2.skills[0].name == "React"
    assert out2.skills[0].proficiency == "Expert"


class MockAsyncSession:
    def __init__(self) -> None:
        self.added = []

    def add(self, obj) -> None:
        self.added.append(obj)


def test_record_profile_history_delta() -> None:
    actor = User(id=1, full_name="Admin", email="admin@example.com", role=UserRole.super_admin, password_hash="x")
    target = User(id=2, full_name="Member", email="member@example.com", role=UserRole.team_member, password_hash="x")

    old_profile = SkillProfile(
        user_id=2,
        skills=[{"name": "Python", "proficiency": "Beginner"}, {"name": "PHP", "proficiency": None}],
        years_experience=2,
        bio="Old bio",
    )

    new_skills = [
        SkillItem(name="Python", proficiency="Expert"),
        SkillItem(name="Docker", proficiency="Intermediate"),
    ]
    new_bio = "New updated bio"

    db = MockAsyncSession()
    history = record_profile_history(
        db, actor=actor, target_user=target, old_profile=old_profile, new_skills=new_skills, new_bio=new_bio
    )

    assert history is not None
    assert history.user_id == 2
    assert history.actor_id == 1
    assert "Docker (Intermediate)" in history.detail["skills_added"]
    assert "PHP" in history.detail["skills_removed"]
    assert any("Python: Beginner -> Expert" in u for u in history.detail["skills_updated"])
    assert history.detail["bio_changed"] is True
