"""Auth contract tests (T005 — contracts/api.md, FR-018/FR-020, research D4)."""

from sqlalchemy.ext.asyncio import AsyncSession

from tests.helpers import DEFAULT_PASSWORD, login, make_team, make_user


async def test_login_success_sets_cookie_and_me(client, db: AsyncSession) -> None:
    await make_user(db, email="admin@example.com", role="super_admin")
    await db.commit()

    res = await login(client, "admin@example.com")
    assert res.status_code == 200
    assert "tm_session" in res.cookies

    me = await client.get("/api/auth/me")
    assert me.status_code == 200
    body = me.json()
    assert body["email"] == "admin@example.com"
    assert body["role"] == "super_admin"
    assert "password" not in body and "password_hash" not in body


async def test_login_wrong_password_generic_401(client, db: AsyncSession) -> None:
    await make_user(db, email="admin@example.com", role="super_admin")
    await db.commit()

    res = await login(client, "admin@example.com", "wrong-password")
    assert res.status_code == 401
    assert res.json()["detail"] == "Invalid email or password"


async def test_login_unknown_email_same_generic_401(client) -> None:
    res = await login(client, "nobody@example.com")
    assert res.status_code == 401
    assert res.json()["detail"] == "Invalid email or password"


async def test_lockout_after_threshold(client, db: AsyncSession) -> None:
    await make_user(db, email="admin@example.com", role="super_admin")
    await db.commit()

    for _ in range(5):
        assert (await login(client, "admin@example.com", "wrong-password")).status_code == 401
    locked = await login(client, "admin@example.com", DEFAULT_PASSWORD)
    assert locked.status_code == 429


async def test_successful_login_clears_attempts(client, db: AsyncSession) -> None:
    await make_user(db, email="admin@example.com", role="super_admin")
    await db.commit()

    for _ in range(4):
        await login(client, "admin@example.com", "wrong-password")
    assert (await login(client, "admin@example.com")).status_code == 200
    # Attempts were cleared — 5 more failures needed before lockout again.
    for _ in range(5):
        await login(client, "admin@example.com", "wrong-password")
    assert (await login(client, "admin@example.com", "wrong-password")).status_code == 429


async def test_me_unauthenticated_401(client) -> None:
    assert (await client.get("/api/auth/me")).status_code == 401


async def test_logout_invalidates_session(client, db: AsyncSession) -> None:
    await make_user(db, email="admin@example.com", role="super_admin")
    await db.commit()
    await login(client, "admin@example.com")
    assert (await client.get("/api/auth/me")).status_code == 200

    res = await client.post("/api/auth/logout")
    assert res.status_code == 204
    assert (await client.get("/api/auth/me")).status_code == 401


async def test_deactivated_user_session_rejected(client, db: AsyncSession) -> None:
    team = await make_team(db, "Support")
    user = await make_user(db, email="m@example.com", team_id=team.id)
    await db.commit()

    assert (await login(client, "m@example.com")).status_code == 200
    user.is_active = False
    await db.commit()

    assert (await client.get("/api/auth/me")).status_code == 401
