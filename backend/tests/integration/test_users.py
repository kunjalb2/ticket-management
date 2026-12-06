"""User contract tests (T031 — FR-006..FR-011, FR-020, FR-010 last-admin guard)."""

from sqlalchemy.ext.asyncio import AsyncSession

from tests.helpers import login, make_team, make_user


async def _admin(client, db: AsyncSession) -> None:
    await make_user(db, email="admin@example.com", role="super_admin")
    await db.commit()
    await login(client, "admin@example.com")


async def _login_admin(client) -> None:
    """Sign in as the already-seeded admin (client cookies replaced)."""
    await login(client, "admin@example.com")


async def _create_member(client, team_id: int, email: str) -> dict:
    res = await client.post(
        "/api/users",
        json={
            "full_name": "Member",
            "email": email,
            "password": "long-enough-pass",
            "role": "team_member",
            "team_id": team_id,
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


async def test_create_user_happy_path(client, db: AsyncSession) -> None:
    await _admin(client, db)
    team = (await client.post("/api/teams", json={"name": "PHP"})).json()

    res = await client.post(
        "/api/users",
        json={
            "full_name": "Alice",
            "email": "Alice@Example.com",
            "password": "long-enough-pass",
            "role": "team_member",
            "team_id": team["id"],
        },
    )
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["email"] == "alice@example.com"  # normalized lowercase
    assert body["team"]["id"] == team["id"]
    assert "password" not in body and "password_hash" not in body

    # Can actually sign in (SC-001 / US2 scenario 1).
    assert (await login(client, "alice@example.com", "long-enough-pass")).status_code == 200


async def test_duplicate_email_409(client, db: AsyncSession) -> None:
    await _admin(client, db)
    team = (await client.post("/api/teams", json={"name": "PHP"})).json()
    payload = {
        "full_name": "Bob",
        "email": "bob@example.com",
        "password": "long-enough-pass",
        "role": "team_member",
        "team_id": team["id"],
    }
    assert (await client.post("/api/users", json=payload)).status_code == 201
    assert (await client.post("/api/users", json=payload)).status_code == 409


async def test_role_team_consistency_422(client, db: AsyncSession) -> None:
    await _admin(client, db)
    team = (await client.post("/api/teams", json={"name": "PHP"})).json()

    admin_with_team = await client.post(
        "/api/users",
        json={
            "full_name": "S", "email": "s@example.com", "password": "long-enough-pass",
            "role": "super_admin", "team_id": team["id"],
        },
    )
    assert admin_with_team.status_code == 422  # FR-009

    member_without_team = await client.post(
        "/api/users",
        json={
            "full_name": "M", "email": "m@example.com", "password": "long-enough-pass",
            "role": "team_member",
        },
    )
    assert member_without_team.status_code == 422


async def test_assignment_to_inactive_team_422(client, db: AsyncSession) -> None:
    await _admin(client, db)
    team = (await client.post("/api/teams", json={"name": "QA"})).json()
    await client.post(f"/api/teams/{team['id']}/deactivate")

    res = await client.post(
        "/api/users",
        json={
            "full_name": "M", "email": "m@example.com", "password": "long-enough-pass",
            "role": "team_member", "team_id": team["id"],
        },
    )
    assert res.status_code == 422  # FR-003


async def test_move_member_between_teams(client, db: AsyncSession) -> None:
    await _admin(client, db)
    php = (await client.post("/api/teams", json={"name": "PHP"})).json()
    java = (await client.post("/api/teams", json={"name": "Java"})).json()
    member = await _create_member(client, php["id"], "c@example.com")

    res = await client.patch(
        f"/api/users/{member['id']}", json={"team_id": java["id"]}
    )
    assert res.status_code == 200 and res.json()["team"]["id"] == java["id"]

    php_members = await client.get(f"/api/teams/{php['id']}/members")
    assert php_members.status_code == 200 and php_members.json() == []


async def test_last_super_admin_cannot_be_deactivated_or_demoted(
    client, db: AsyncSession
) -> None:
    await _admin(client, db)  # exactly one active super_admin
    admin = (await client.get("/api/auth/me")).json()

    demote = await client.patch(f"/api/users/{admin['id']}", json={"role": "team_member"})
    assert demote.status_code == 422  # FR-010

    second_admin = await client.post(
        "/api/users",
        json={
            "full_name": "A2", "email": "a2@example.com", "password": "long-enough-pass",
            "role": "super_admin",
        },
    )
    assert second_admin.status_code == 201

    # Deactivating one of the two is allowed (not the last one).
    off = await client.patch(
        f"/api/users/{second_admin.json()['id']}", json={"is_active": False}
    )
    assert off.status_code == 200
    # But deactivating the remaining one is refused again.
    assert (
        await client.patch(f"/api/users/{admin['id']}", json={"is_active": False})
    ).status_code == 422


async def test_reset_password_invalidates_sessions(client, db: AsyncSession) -> None:
    await _admin(client, db)
    team = (await client.post("/api/teams", json={"name": "PHP"})).json()
    member = await _create_member(client, team["id"], "d@example.com")

    client.cookies.clear()
    assert (await login(client, "d@example.com", "long-enough-pass")).status_code == 200

    await _login_admin(client)
    reset = await client.post(
        f"/api/users/{member['id']}/reset-password",
        json={"new_password": "brand-new-pass"},
    )
    assert reset.status_code == 204

    client.cookies.clear()
    assert (await login(client, "d@example.com", "long-enough-pass")).status_code == 401
    assert (await login(client, "d@example.com", "brand-new-pass")).status_code == 200


async def test_deactivation_kills_inflight_session(client, db: AsyncSession) -> None:
    await _admin(client, db)
    team = (await client.post("/api/teams", json={"name": "PHP"})).json()
    member = await _create_member(client, team["id"], "e@example.com")

    client.cookies.clear()
    await login(client, "e@example.com", "long-enough-pass")
    assert (await client.get("/api/auth/me")).status_code == 200

    await _login_admin(client)
    off = await client.patch(f"/api/users/{member['id']}", json={"is_active": False})
    assert off.status_code == 200
    # Admin's own session still works; the deactivated member's is gone (FR-011/SC-005).
    assert (await client.get("/api/auth/me")).status_code == 200
    client.cookies.clear()
    assert (await login(client, "e@example.com", "long-enough-pass")).status_code == 401


async def test_role_matrix_users_endpoints(client, db: AsyncSession) -> None:
    team = await make_team(db, "PHP")
    await make_user(db, email="lead@example.com", role="team_leader", team_id=team.id)
    await make_user(db, email="mem@example.com", role="team_member", team_id=team.id)
    await db.commit()

    for email in ("lead@example.com", "mem@example.com"):
        await login(client, email)
        assert (await client.get("/api/users")).status_code == 403
        assert (
            await client.post(
                "/api/users",
                json={
                    "full_name": "X", "email": "x@example.com",
                    "password": "long-enough-pass", "role": "team_member",
                    "team_id": team.id,
                },
            )
        ).status_code == 403
        assert (await client.patch("/api/users/1", json={})).status_code == 403
        assert (
            await client.post("/api/users/1/reset-password", json={"new_password": "whatever-long"})
        ).status_code == 403
