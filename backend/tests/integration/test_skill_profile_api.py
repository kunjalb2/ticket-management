"""Integration tests for self-service skill profile API (feature 007 — US1)."""

from sqlalchemy.ext.asyncio import AsyncSession

from tests.helpers import login, make_team, make_user


async def test_self_service_profile_roundtrip(client, db: AsyncSession) -> None:
    team = await make_team(db, "Development")
    user = await make_user(db, email="dev@example.com", role="team_member", team_id=team.id)
    await db.commit()
    await login(client, "dev@example.com")

    # Initial get on user without profile returns 200 with empty profile
    res_initial = await client.get("/api/me/skill-profile")
    assert res_initial.status_code == 200
    assert res_initial.json()["skills"] == []
    assert res_initial.json()["bio"] == ""

    # Upsert with 3 skills, proficiencies, and bio
    payload = {
        "skills": [
            {"name": "Python", "proficiency": "Expert"},
            {"name": "Docker", "proficiency": "Intermediate"},
            {"name": "SQL", "proficiency": None},
        ],
        "years_experience": 4,
        "bio": "Full-stack developer with 4 years experience.",
    }
    put_res = await client.put("/api/me/skill-profile", json=payload)
    assert put_res.status_code == 200
    data = put_res.json()
    assert len(data["skills"]) == 3
    assert data["skills"][0] == {"name": "Python", "proficiency": "Expert"}
    assert data["skills"][1] == {"name": "Docker", "proficiency": "Intermediate"}
    assert data["skills"][2] == {"name": "SQL", "proficiency": None}
    assert data["bio"] == payload["bio"]
    assert data["years_experience"] == 4

    # Subsequent GET returns the persisted data
    get_res = await client.get("/api/me/skill-profile")
    assert get_res.status_code == 200
    assert get_res.json()["skills"] == data["skills"]
    assert get_res.json()["bio"] == payload["bio"]


async def test_self_service_empty_skills_and_bio_valid(client, db: AsyncSession) -> None:
    user = await make_user(db, email="empty@example.com", role="super_admin")
    await db.commit()
    await login(client, "empty@example.com")

    # Empty skills list and empty bio are completely valid (FR-004)
    res = await client.put(
        "/api/me/skill-profile",
        json={"skills": [], "years_experience": 0, "bio": ""},
    )
    assert res.status_code == 200
    assert res.json()["skills"] == []
    assert res.json()["bio"] == ""


async def test_self_service_rejects_duplicates(client, db: AsyncSession) -> None:
    user = await make_user(db, email="dup@example.com", role="team_member")
    await db.commit()
    await login(client, "dup@example.com")

    res = await client.put(
        "/api/me/skill-profile",
        json={
            "skills": [
                {"name": "Postgres", "proficiency": "Beginner"},
                {"name": "postgres", "proficiency": "Expert"},
            ],
            "years_experience": 1,
            "bio": "",
        },
    )
    assert res.status_code == 422
    assert "Duplicate skill tag" in res.text
