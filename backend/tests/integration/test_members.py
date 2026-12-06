"""Roster contract tests (T036 — FR-013/FR-014, clarified leadership)."""

from sqlalchemy.ext.asyncio import AsyncSession

from tests.helpers import login, make_team, make_user


async def test_super_admin_reads_any_roster(client, db: AsyncSession) -> None:
    await make_user(db, email="admin@example.com", role="super_admin")
    team = await make_team(db, "PHP")
    await make_user(db, email="a@example.com", role="team_member", team_id=team.id)
    await make_user(db, email="b@example.com", role="team_member", team_id=team.id)
    await db.commit()

    await login(client, "admin@example.com")
    res = await client.get(f"/api/teams/{team.id}/members")
    assert res.status_code == 200
    members = res.json()
    assert len(members) == 2
    assert {m["email"] for m in members} == {"a@example.com", "b@example.com"}
    assert set(members[0]) == {"id", "full_name", "email", "role"}  # MemberPublic shape


async def test_leader_reads_team_they_lead(client, db: AsyncSession) -> None:
    team = await make_team(db, "PHP")
    leader = await make_user(db, email="lead@example.com", role="team_leader")
    member = await make_user(db, email="m@example.com", role="team_member", team_id=team.id)
    from app.models.team_leader import TeamLeader

    db.add(TeamLeader(team_id=team.id, user_id=leader.id))
    await db.commit()

    await login(client, "lead@example.com")
    res = await client.get(f"/api/teams/{team.id}/members")
    assert res.status_code == 200
    emails = {m["email"] for m in res.json()}
    assert emails == {"m@example.com"}  # roster lists members only
    assert leader.email not in emails  # non-member leader not listed (US3)


async def test_leader_leading_two_teams_reads_both(client, db: AsyncSession) -> None:
    php = await make_team(db, "PHP")
    java = await make_team(db, "Java")
    leader = await make_user(db, email="poly@example.com", role="team_leader")
    await make_user(db, email="p@example.com", role="team_member", team_id=php.id)
    await make_user(db, email="j@example.com", role="team_member", team_id=java.id)
    from app.models.team_leader import TeamLeader

    db.add(TeamLeader(team_id=php.id, user_id=leader.id))
    db.add(TeamLeader(team_id=java.id, user_id=leader.id))
    await db.commit()

    await login(client, "poly@example.com")
    assert (await client.get(f"/api/teams/{php.id}/members")).status_code == 200
    assert (await client.get(f"/api/teams/{java.id}/members")).status_code == 200


async def test_leader_denied_team_they_do_not_lead(client, db: AsyncSession) -> None:
    php = await make_team(db, "PHP")
    java = await make_team(db, "Java")
    leader = await make_user(db, email="lead@example.com", role="team_leader")
    from app.models.team_leader import TeamLeader

    db.add(TeamLeader(team_id=php.id, user_id=leader.id))
    await db.commit()

    await login(client, "lead@example.com")
    res = await client.get(f"/api/teams/{java.id}/members")
    assert res.status_code == 403  # FR-014


async def test_member_and_unauthenticated_denied(client, db: AsyncSession) -> None:
    team = await make_team(db, "PHP")
    await make_user(db, email="m@example.com", role="team_member", team_id=team.id)
    await db.commit()

    await login(client, "m@example.com")
    assert (await client.get(f"/api/teams/{team.id}/members")).status_code == 403

    client.cookies.clear()
    assert (await client.get(f"/api/teams/{team.id}/members")).status_code == 401


async def test_removed_leader_loses_access(client, db: AsyncSession) -> None:
    await make_user(db, email="admin@example.com", role="super_admin")
    team = await make_team(db, "PHP")
    leader = await make_user(db, email="lead@example.com", role="team_leader")
    from app.models.team_leader import TeamLeader

    db.add(TeamLeader(team_id=team.id, user_id=leader.id))
    await db.commit()

    await login(client, "admin@example.com")
    removed = await client.delete(f"/api/teams/{team.id}/leaders/{leader.id}")
    assert removed.status_code == 200

    client.cookies.clear()
    await login(client, "lead@example.com")
    assert (await client.get(f"/api/teams/{team.id}/members")).status_code == 403


async def test_led_teams_listing(client, db: AsyncSession) -> None:
    """GET /api/teams/led returns exactly the teams the caller leads."""
    php = await make_team(db, "PHP")
    java = await make_team(db, "Java")
    qa = await make_team(db, "QA")
    leader = await make_user(db, email="poly@example.com", role="team_leader")
    await make_user(db, email="solo@example.com", role="team_leader")
    from app.models.team_leader import TeamLeader

    db.add(TeamLeader(team_id=php.id, user_id=leader.id))
    db.add(TeamLeader(team_id=java.id, user_id=leader.id))
    await db.commit()

    await login(client, "poly@example.com")
    res = await client.get("/api/teams/led")
    assert res.status_code == 200
    names = {t["name"] for t in res.json()}
    assert names == {"PHP", "Java"}  # leads two; not QA

    client.cookies.clear()
    await login(client, "solo@example.com")
    res = await client.get("/api/teams/led")
    assert res.status_code == 200 and res.json() == []

    # Members and unauthenticated callers are refused.
    client.cookies.clear()
    assert (await client.get("/api/teams/led")).status_code == 401
