"""Integration tests for UserHistory audit trail API (feature 007 — US5)."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.team_leader import TeamLeader
from tests.helpers import login, make_team, make_user


async def test_user_history_audit_trail_and_permissions(
    client, db: AsyncSession
) -> None:
    team = await make_team(db, "Engineering")
    other_team = await make_team(db, "Marketing")

    admin = await make_user(db, email="admin_auditor@example.com", role="super_admin")
    leader = await make_user(db, email="lead_auditor@example.com", role="team_leader", team_id=team.id)
    other_lead = await make_user(db, email="other_lead@example.com", role="team_leader", team_id=other_team.id)
    member = await make_user(db, email="dev_member@example.com", role="team_member", team_id=team.id)

    db.add(TeamLeader(team_id=team.id, user_id=leader.id))
    db.add(TeamLeader(team_id=other_team.id, user_id=other_lead.id))
    await db.commit()

    # 1. Leader updates member's skills
    await login(client, "lead_auditor@example.com")
    put_res = await client.put(
        f"/api/users/{member.id}/skill-profile",
        json={
            "skills": [
                {"name": "Rust", "proficiency": "Intermediate"},
                {"name": "C++", "proficiency": "Expert"},
            ],
            "years_experience": 4,
            "bio": "Systems programmer.",
        },
    )
    assert put_res.status_code == 200

    # 2. Leader reads member's history (200 OK)
    history_res = await client.get(f"/api/users/{member.id}/history")
    assert history_res.status_code == 200
    entries = history_res.json()
    assert len(entries) >= 1
    latest = entries[0]
    assert latest["user_id"] == member.id
    assert latest["actor_id"] == leader.id
    assert latest["actor_name"] == leader.full_name
    assert latest["event_type"] == "skill_profile_updated"
    assert "Rust (Intermediate)" in latest["detail"]["skills_added"]
    assert "C++ (Expert)" in latest["detail"]["skills_added"]
    assert latest["detail"]["bio_changed"] is True

    # 3. Member reads their own history (200 OK)
    await login(client, "dev_member@example.com")
    member_history_res = await client.get(f"/api/users/{member.id}/history")
    assert member_history_res.status_code == 200
    assert len(member_history_res.json()) >= 1

    # 4. Other team leader CANNOT view member's history (403 Forbidden)
    await login(client, "other_lead@example.com")
    assert (await client.get(f"/api/users/{member.id}/history")).status_code == 403

    # 5. Super Admin CAN view history (200 OK)
    await login(client, "admin_auditor@example.com")
    admin_history_res = await client.get(f"/api/users/{member.id}/history")
    assert admin_history_res.status_code == 200
