"""Skill profile contract tests (updated for feature 007 — available to all users)."""

from sqlalchemy.ext.asyncio import AsyncSession

from tests.helpers import login, make_team, make_user

PROFILE = {
    "skills": [
        {"name": "Database", "proficiency": "Expert"},
        {"name": "QA", "proficiency": "Intermediate"},
    ],
    "years_experience": 5,
    "bio": "Test automation and databases.",
}


async def _member(client, db: AsyncSession, email: str = "mem@example.com"):
    team = await make_team(db, "Support")
    user = await make_user(db, email=email, role="team_member", team_id=team.id)
    await db.commit()
    await login(client, email)
    return user


async def test_create_then_update_roundtrip(client, db: AsyncSession) -> None:
    await _member(client, db)

    # Initial get returns 200 with empty profile
    initial = await client.get("/api/me/skill-profile")
    assert initial.status_code == 200
    assert initial.json()["skills"] == []

    created = await client.put("/api/me/skill-profile", json=PROFILE)
    assert created.status_code == 200
    assert created.json()["skills"] == PROFILE["skills"]
    assert created.json()["years_experience"] == 5

    updated = await client.put(
        "/api/me/skill-profile",
        json={"skills": [{"name": "PHP", "proficiency": "Beginner"}], "years_experience": 6, "bio": "Updated."},
    )
    assert updated.status_code == 200
    assert updated.json()["years_experience"] == 6
    assert updated.json()["skills"] == [{"name": "PHP", "proficiency": "Beginner"}]


async def test_empty_skills_allowed(client, db: AsyncSession) -> None:
    await _member(client, db)
    res = await client.put(
        "/api/me/skill-profile", json={"skills": [], "years_experience": 1, "bio": ""}
    )
    assert res.status_code == 200
    assert res.json()["skills"] == []


async def test_years_out_of_range_422(client, db: AsyncSession) -> None:
    await _member(client, db)
    res = await client.put(
        "/api/me/skill-profile",
        json={"skills": [{"name": "QA"}], "years_experience": 51, "bio": ""},
    )
    assert res.status_code == 422


async def test_non_support_member_can_manage_profile(client, db: AsyncSession) -> None:
    team = await make_team(db, "PHP")
    await make_user(db, email="phpdev@example.com", role="team_member", team_id=team.id)
    await db.commit()
    await login(client, "phpdev@example.com")

    # Feature 007: Any user can manage their own skill profile
    assert (await client.get("/api/me/skill-profile")).status_code == 200
    assert (await client.put("/api/me/skill-profile", json=PROFILE)).status_code == 200


async def test_super_admin_can_manage_own_profile(client, db: AsyncSession) -> None:
    await make_user(db, email="admin@example.com", role="super_admin")
    await db.commit()
    await login(client, "admin@example.com")
    assert (await client.put("/api/me/skill-profile", json=PROFILE)).status_code == 200
