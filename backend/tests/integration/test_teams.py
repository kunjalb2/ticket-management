"""Team contract tests (T023 — contracts/api.md, FR-001..FR-005, clarified multi-leader)."""

from sqlalchemy.ext.asyncio import AsyncSession

from tests.helpers import login, make_team, make_user


async def _admin(client, db: AsyncSession) -> None:
    await make_user(db, email="admin@example.com", role="super_admin")
    await db.commit()
    await login(client, "admin@example.com")


async def test_team_full_happy_path(client, db: AsyncSession) -> None:
    await _admin(client, db)

    created = await client.post(
        "/api/teams", json={"name": "PHP", "description": "PHP team"}
    )
    assert created.status_code == 201
    team = created.json()
    assert team["name"] == "PHP" and team["is_active"] is True
    assert team["leaders"] == [] and team["member_count"] == 0

    listed = await client.get("/api/teams")
    assert listed.status_code == 200 and len(listed.json()) == 1

    got = await client.get(f"/api/teams/{team['id']}")
    assert got.status_code == 200 and got.json()["id"] == team["id"]

    patched = await client.patch(
        f"/api/teams/{team['id']}", json={"name": "PHP Core"}
    )
    assert patched.status_code == 200 and patched.json()["name"] == "PHP Core"

    leader = await make_user(db, email="lead@example.com", role="team_leader")
    await db.commit()
    add1 = await client.post(
        f"/api/teams/{team['id']}/leaders", json={"user_id": leader.id}
    )
    add2_user = await make_user(db, email="lead2@example.com", role="team_leader")
    await db.commit()
    add2 = await client.post(
        f"/api/teams/{team['id']}/leaders", json={"user_id": add2_user.id}
    )
    assert add1.status_code == 200 and add2.status_code == 200
    assert len(add2.json()["leaders"]) == 2  # multiple leaders allowed

    removed = await client.delete(f"/api/teams/{team['id']}/leaders/{leader.id}")
    assert removed.status_code == 200 and len(removed.json()["leaders"]) == 1

    deactivated = await client.post(f"/api/teams/{team['id']}/deactivate")
    assert deactivated.status_code == 200 and deactivated.json()["is_active"] is False
    reactivated = await client.post(f"/api/teams/{team['id']}/reactivate")
    assert reactivated.status_code == 200 and reactivated.json()["is_active"] is True


async def test_duplicate_team_name_409(client, db: AsyncSession) -> None:
    await _admin(client, db)
    assert (await client.post("/api/teams", json={"name": "QA"})).status_code == 201
    dup = await client.post("/api/teams", json={"name": "qa"})
    assert dup.status_code == 409  # case-insensitive uniqueness


async def test_leader_eligibility_rules(client, db: AsyncSession) -> None:
    await _admin(client, db)
    team = (await client.post("/api/teams", json={"name": "Java"})).json()

    member = await make_user(db, email="mem@example.com", role="team_member", team_id=team["id"])
    inactive_leader = await make_user(
        db, email="idle@example.com", role="team_leader", active=False
    )
    await db.commit()

    # Wrong role → 422 (clarified Q3: active team_leader role required).
    wrong_role = await client.post(
        f"/api/teams/{team['id']}/leaders", json={"user_id": member.id}
    )
    assert wrong_role.status_code == 422
    # Inactive user → 422.
    inactive = await client.post(
        f"/api/teams/{team['id']}/leaders", json={"user_id": inactive_leader.id}
    )
    assert inactive.status_code == 422


async def test_same_user_leads_two_teams(client, db: AsyncSession) -> None:
    await _admin(client, db)
    php = (await client.post("/api/teams", json={"name": "PHP"})).json()
    java = (await client.post("/api/teams", json={"name": "Java"})).json()
    leader = await make_user(db, email="poly@example.com", role="team_leader")
    await db.commit()

    r1 = await client.post(f"/api/teams/{php['id']}/leaders", json={"user_id": leader.id})
    r2 = await client.post(f"/api/teams/{java['id']}/leaders", json={"user_id": leader.id})
    assert r1.status_code == 200 and r2.status_code == 200  # clarified Q2: no restriction
    assert (await client.get(f"/api/teams/{php['id']}")).json()["leaders"][0]["id"] == leader.id


async def test_duplicate_leader_409(client, db: AsyncSession) -> None:
    await _admin(client, db)
    team = (await client.post("/api/teams", json={"name": ".NET"})).json()
    leader = await make_user(db, email="lead@example.com", role="team_leader")
    await db.commit()
    await client.post(f"/api/teams/{team['id']}/leaders", json={"user_id": leader.id})
    dup = await client.post(f"/api/teams/{team['id']}/leaders", json={"user_id": leader.id})
    assert dup.status_code == 409


async def test_inactive_team_blocks_leader_assignment(client, db: AsyncSession) -> None:
    await _admin(client, db)
    team = (await client.post("/api/teams", json={"name": "QA"})).json()
    await client.post(f"/api/teams/{team['id']}/deactivate")
    leader = await make_user(db, email="lead@example.com", role="team_leader")
    await db.commit()
    res = await client.post(f"/api/teams/{team['id']}/leaders", json={"user_id": leader.id})
    assert res.status_code == 422  # FR-003


async def test_role_matrix_teams_endpoints(client, db: AsyncSession) -> None:
    """Non-admin roles get 403 on every team endpoint (FR-012)."""
    team = await make_team(db, "PHP")
    leader = await make_user(db, email="lead@example.com", role="team_leader", team_id=team.id)
    await make_user(db, email="mem@example.com", role="team_member", team_id=team.id)
    await db.commit()

    for email in ("lead@example.com", "mem@example.com"):
        await login(client, email)
        assert (await client.get("/api/teams")).status_code == 403
        assert (await client.post("/api/teams", json={"name": "X"})).status_code == 403
        assert (await client.patch(f"/api/teams/{team.id}", json={})).status_code == 403
        assert (await client.post(f"/api/teams/{team.id}/deactivate")).status_code == 403
        assert (
            await client.post(f"/api/teams/{team.id}/leaders", json={"user_id": leader.id})
        ).status_code == 403

    client.cookies.clear()
    assert (await client.get("/api/teams")).status_code == 401
