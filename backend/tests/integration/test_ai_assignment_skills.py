"""Integration tests for AI candidate gathering reflection of updated skills (feature 007 — US4)."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.skill_profile import SkillProfileIn
from app.services import ai_assignment_service, skill_profile_service
from tests.helpers import make_team, make_user


async def test_gather_candidates_reflects_updated_skills_immediately(
    client, db: AsyncSession
) -> None:
    support = await make_team(db, "Support")
    member = await make_user(db, email="sup_eng@example.com", role="team_member", team_id=support.id)
    await db.commit()

    # Initially member has no profile -> not in candidate list
    candidates_0 = await ai_assignment_service._gather_candidates(db)
    assert not any(c.member_id == member.id for c in candidates_0)

    # 1. Add skill profile with Kubernetes
    await skill_profile_service.upsert_profile(
        db,
        target_user=member,
        data=SkillProfileIn(
            skills=[
                {"name": "Kubernetes", "proficiency": "Expert"},
                {"name": "Golang", "proficiency": "Intermediate"},
            ],
            years_experience=5,
            bio="Kubernetes operator author.",
        ),
        actor=member,
    )

    candidates_1 = await ai_assignment_service._gather_candidates(db)
    target = next((c for c in candidates_1 if c.member_id == member.id), None)
    assert target is not None
    assert "Kubernetes (Expert)" in target.skills
    assert "Golang (Intermediate)" in target.skills
    assert target.bio == "Kubernetes operator author."

    # 2. Update profile to remove Golang and add Rust
    await skill_profile_service.upsert_profile(
        db,
        target_user=member,
        data=SkillProfileIn(
            skills=[
                {"name": "Kubernetes", "proficiency": "Expert"},
                {"name": "Rust", "proficiency": "Beginner"},
            ],
            years_experience=6,
            bio="Updated bio.",
        ),
        actor=member,
    )

    candidates_2 = await ai_assignment_service._gather_candidates(db)
    target_updated = next(c for c in candidates_2 if c.member_id == member.id)
    assert "Rust (Beginner)" in target_updated.skills
    assert not any("Golang" in s for s in target_updated.skills)
