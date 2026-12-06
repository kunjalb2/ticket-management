"""Integration tests for delegated user skill profile API (feature 007 — US2)."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.team_leader import TeamLeader
from tests.helpers import login, make_team, make_user


async def test_delegated_profile_management_permissions(client, db: AsyncSession) -> None:
    # Setup teams
    alpha = await make_team(db, "Alpha")
    beta = await make_team(db, "Beta")

    # Setup users
    admin = await make_user(db, email="admin_user@example.com", role="super_admin")
    alpha_leader = await make_user(db, email="alpha_lead@example.com", role="team_leader", team_id=alpha.id)
    beta_leader = await make_user(db, email="beta_lead@example.com", role="team_leader", team_id=beta.id)
    alpha_member = await make_user(db, email="alpha_mem@example.com", role="team_member", team_id=alpha.id)
    peer_member = await make_user(db, email="peer_mem@example.com", role="team_member", team_id=alpha.id)

    # Assign team leaders in junction table
    db.add(TeamLeader(team_id=alpha.id, user_id=alpha_leader.id))
    db.add(TeamLeader(team_id=beta.id, user_id=beta_leader.id))
    await db.commit()

    skill_payload = {
        "skills": [
            {"name": "Java", "proficiency": "Expert"},
            {"name": "Spring", "proficiency": "Intermediate"},
        ],
        "years_experience": 3,
        "bio": "Java backend engineer.",
    }

    # 1. Team Leader of Alpha can view and update Alpha Member
    await login(client, "alpha_lead@example.com")
    get_res = await client.get(f"/api/users/{alpha_member.id}/skill-profile")
    assert get_res.status_code == 200
    assert get_res.json()["skills"] == []

    put_res = await client.put(f"/api/users/{alpha_member.id}/skill-profile", json=skill_payload)
    assert put_res.status_code == 200
    assert len(put_res.json()["skills"]) == 2

    # 2. Beta Leader (different team) CANNOT view or edit Alpha Member (403 Forbidden)
    await login(client, "beta_lead@example.com")
    assert (await client.get(f"/api/users/{alpha_member.id}/skill-profile")).status_code == 403
    assert (await client.put(f"/api/users/{alpha_member.id}/skill-profile", json=skill_payload)).status_code == 403

    # 3. Peer member CANNOT view or edit another member (403 Forbidden)
    await login(client, "peer_mem@example.com")
    assert (await client.get(f"/api/users/{alpha_member.id}/skill-profile")).status_code == 403
    assert (await client.put(f"/api/users/{alpha_member.id}/skill-profile", json=skill_payload)).status_code == 403

    # 4. Alpha member themself CAN view and edit via the user endpoint (200 OK)
    await login(client, "alpha_mem@example.com")
    self_res = await client.get(f"/api/users/{alpha_member.id}/skill-profile")
    assert self_res.status_code == 200
    assert self_res.json()["bio"] == "Java backend engineer."

    # 5. Super Admin CAN view and edit anyone
    await login(client, "admin_user@example.com")
    admin_put = await client.put(
        f"/api/users/{alpha_member.id}/skill-profile",
        json={"skills": [{"name": "Kotlin", "proficiency": "Beginner"}], "years_experience": 4, "bio": "Updated by admin."},
    )
    assert admin_put.status_code == 200
    assert admin_put.json()["skills"] == [{"name": "Kotlin", "proficiency": "Beginner"}]

    # 6. Non-existent user returns 404
    assert (await client.get("/api/users/999999/skill-profile")).status_code == 404
