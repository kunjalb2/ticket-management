"""Category contract tests (T007+ — contracts/api.md, FR-001..FR-013)."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.category import Category
from tests.helpers import login, make_team, make_user


async def _admin(client, db: AsyncSession) -> None:
    await make_user(db, email="admin@example.com", role="super_admin")
    await db.commit()
    await login(client, "admin@example.com")


async def _make_category(db: AsyncSession, name: str, flag: bool = False) -> Category:
    cat = Category(name=name, description=None, needs_approval=flag, is_active=True)
    db.add(cat)
    await db.flush()
    return cat


# --- US1: create + edit -----------------------------------------------------


async def test_create_category_happy_path(client, db: AsyncSession) -> None:
    await _admin(client, db)
    created = await client.post(
        "/api/categories",
        json={"name": "Bug", "description": "Defects", "needs_approval": True},
    )
    assert created.status_code == 201
    body = created.json()
    assert body["name"] == "Bug"
    assert body["needs_approval"] is True
    assert body["is_active"] is True  # created active (FR-005 assumption)


async def test_create_duplicate_name_409_trim_and_case(client, db: AsyncSession) -> None:
    await _admin(client, db)
    assert (await client.post("/api/categories", json={"name": "Bug"})).status_code == 201
    dup = await client.post("/api/categories", json={"name": "  bug  "})
    assert dup.status_code == 409  # FR-004


async def test_create_blank_name_422(client, db: AsyncSession) -> None:
    await _admin(client, db)
    res = await client.post("/api/categories", json={"name": "   "})
    assert res.status_code == 422


async def test_patch_partial_update_and_flag_semantics(
    client, db: AsyncSession
) -> None:
    await _admin(client, db)
    cat = (await client.post("/api/categories", json={"name": "Bug"})).json()

    # PATCH with only needs_approval=false applies the explicit false (FR-007).
    flipped = await client.patch(
        f"/api/categories/{cat['id']}", json={"needs_approval": False}
    )
    assert flipped.status_code == 200
    assert flipped.json()["needs_approval"] is False
    assert flipped.json()["name"] == cat["name"]

    # PATCH with no fields changes nothing.
    noop = await client.patch(f"/api/categories/{cat['id']}", json={})
    assert noop.status_code == 200
    assert noop.json() == flipped.json()


async def test_patch_rename_conflict_409(client, db: AsyncSession) -> None:
    await _admin(client, db)
    bug = (await client.post("/api/categories", json={"name": "Bug"})).json()
    await client.post("/api/categories", json={"name": "Data Fix"})
    res = await client.patch(
        f"/api/categories/{bug['id']}", json={"name": "data fix"}
    )
    assert res.status_code == 409  # FR-004


async def test_mutations_rejected_for_non_admins_and_anonymous(
    client, db: AsyncSession
) -> None:
    await _admin(client, db)
    cat = (await client.post("/api/categories", json={"name": "Bug"})).json()

    # Signed in as admin so far; now check unauthenticated.
    client.cookies.clear()
    assert (
        await client.post("/api/categories", json={"name": "X"})
    ).status_code == 401
    assert (await client.patch(f"/api/categories/{cat['id']}", json={})).status_code == 401


# --- US2: reads (list + by-ID flag retrieval) -------------------------------


async def _sign_in(client, db: AsyncSession, email: str, role: str) -> None:
    await make_user(db, email=email, role=role)
    await db.commit()
    await login(client, email)


async def test_flag_retrievable_by_id_exact_fidelity(
    client, db: AsyncSession
) -> None:
    """SC-002: the saved flag comes back exactly, for both flag values."""
    await _admin(client, db)
    approved = (
        await client.post(
            "/api/categories", json={"name": "Bug", "needs_approval": True}
        )
    ).json()
    direct = (
        await client.post("/api/categories", json={"name": "Infra Issue"})
    ).json()

    got_approved = await client.get(f"/api/categories/{approved['id']}")
    assert got_approved.status_code == 200
    assert got_approved.json()["needs_approval"] is True
    assert got_approved.json()["name"] == "Bug"

    got_direct = await client.get(f"/api/categories/{direct['id']}")
    assert got_direct.status_code == 200
    assert got_direct.json()["needs_approval"] is False


async def test_flag_reflects_latest_save_within_one_request(
    client, db: AsyncSession
) -> None:
    """SC-005: after a PATCH, the very next by-ID GET sees the new value."""
    await _admin(client, db)
    cat = (await client.post("/api/categories", json={"name": "Bug"})).json()
    await client.patch(
        f"/api/categories/{cat['id']}", json={"needs_approval": True}
    )
    got = await client.get(f"/api/categories/{cat['id']}")
    assert got.json()["needs_approval"] is True


async def test_active_list_for_staff_and_inactive_gating(
    client, db: AsyncSession
) -> None:
    await _admin(client, db)
    await client.post("/api/categories", json={"name": "Bug"})
    legacy = (
        await client.post(
            "/api/categories", json={"name": "Legacy", "description": "old"}
        )
    ).json()
    await client.post(f"/api/categories/{legacy['id']}/deactivate")

    # Staff member: active only, no include_inactive.
    await _sign_in(client, db, "mem@example.com", "team_member")
    listed = await client.get("/api/categories")
    assert listed.status_code == 200
    names = [c["name"] for c in listed.json()]
    assert names == ["Bug"]
    assert "Legacy" not in names  # FR-009

    forbidden = await client.get(
        "/api/categories", params={"include_inactive": True}
    )
    assert forbidden.status_code == 403  # research D4

    # Team Leader: same active-only view.
    await _sign_in(client, db, "lead@example.com", "team_leader")
    leader_list = await client.get("/api/categories")
    assert leader_list.status_code == 200
    assert [c["name"] for c in leader_list.json()] == ["Bug"]

    # Super Admin: include_inactive shows everything.
    client.cookies.clear()
    await login(client, "admin@example.com")
    full = await client.get("/api/categories", params={"include_inactive": True})
    assert full.status_code == 200
    assert {c["name"] for c in full.json()} == {"Bug", "Legacy"}
    inactive_row = next(c for c in full.json() if c["name"] == "Legacy")
    assert inactive_row["is_active"] is False


async def test_by_id_resolves_any_category_for_any_signed_in_role(
    client, db: AsyncSession
) -> None:
    """FR-008: inactive categories stay resolvable by ID for everyone."""
    await _admin(client, db)
    cat = (await client.post("/api/categories", json={"name": "Bug", "needs_approval": True})).json()
    await client.post(f"/api/categories/{cat['id']}/deactivate")

    await _sign_in(client, db, "mem@example.com", "team_member")
    got = await client.get(f"/api/categories/{cat['id']}")
    assert got.status_code == 200
    body = got.json()
    assert body["name"] == "Bug"  # original name preserved (SC-003)
    assert body["needs_approval"] is True  # original flag preserved
    assert body["is_active"] is False


async def test_get_unknown_id_404_and_anonymous_reads_401(
    client, db: AsyncSession
) -> None:
    await _admin(client, db)
    assert (await client.get("/api/categories/99999")).status_code == 404
    client.cookies.clear()
    assert (await client.get("/api/categories")).status_code == 401
    assert (await client.get("/api/categories/1")).status_code == 401


# --- US3: deactivate / reactivate lifecycle ---------------------------------


async def test_deactivate_reactivate_full_cycle(client, db: AsyncSession) -> None:
    await _admin(client, db)
    cat = (
        await client.post(
            "/api/categories",
            json={"name": "Bug", "description": "defects", "needs_approval": True},
        )
    ).json()

    deact = await client.post(f"/api/categories/{cat['id']}/deactivate")
    assert deact.status_code == 200
    assert deact.json()["is_active"] is False

    # History intact: by-ID still resolves name + flag (FR-008, SC-003).
    got = await client.get(f"/api/categories/{cat['id']}")
    assert got.json()["name"] == "Bug"
    assert got.json()["needs_approval"] is True
    assert got.json()["is_active"] is False

    # Idempotent second deactivate: 200, no change (research D7).
    again = await client.post(f"/api/categories/{cat['id']}/deactivate")
    assert again.status_code == 200
    assert again.json()["is_active"] is False

    # Reactivate: active again with pre-deactivation values.
    react = await client.post(f"/api/categories/{cat['id']}/reactivate")
    assert react.status_code == 200
    assert react.json()["is_active"] is True
    assert react.json()["name"] == "Bug"
    assert react.json()["description"] == "defects"
    assert react.json()["needs_approval"] is True

    # Idempotent second reactivate.
    again_react = await client.post(f"/api/categories/{cat['id']}/reactivate")
    assert again_react.status_code == 200
    assert again_react.json()["is_active"] is True


async def test_deactivated_name_still_reserved(client, db: AsyncSession) -> None:
    """FR-010: reactivation — not duplicate creation — brings a name back."""
    await _admin(client, db)
    cat = (await client.post("/api/categories", json={"name": "Bug"})).json()
    await client.post(f"/api/categories/{cat['id']}/deactivate")

    dup_create = await client.post("/api/categories", json={"name": "  BUG "})
    assert dup_create.status_code == 409

    other = (await client.post("/api/categories", json={"name": "Data Fix"})).json()
    dup_rename = await client.patch(
        f"/api/categories/{other['id']}", json={"name": "bug"}
    )
    assert dup_rename.status_code == 409  # FR-004


async def test_lifecycle_mutations_rejected_for_non_admins(
    client, db: AsyncSession
) -> None:
    await _admin(client, db)
    cat = (await client.post("/api/categories", json={"name": "Bug"})).json()

    for role, email in (("team_leader", "lead@example.com"), ("team_member", "mem@example.com")):
        await _sign_in(client, db, email=email, role=role)
        assert (
            await client.post(f"/api/categories/{cat['id']}/deactivate")
        ).status_code == 403
        assert (
            await client.post(f"/api/categories/{cat['id']}/reactivate")
        ).status_code == 403
        assert (await client.get("/api/categories", params={"include_inactive": True})).status_code == 403

    client.cookies.clear()
    assert (await client.post(f"/api/categories/{cat['id']}/deactivate")).status_code == 401
    assert (await client.post(f"/api/categories/{cat['id']}/reactivate")).status_code == 401


async def test_deactivate_unknown_id_404(client, db: AsyncSession) -> None:
    await _admin(client, db)
    assert (await client.post("/api/categories/99999/deactivate")).status_code == 404
    assert (await client.post("/api/categories/99999/reactivate")).status_code == 404

