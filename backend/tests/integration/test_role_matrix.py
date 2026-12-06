"""FR-012 role sweep (T043): every endpoint × every role — SC-002.

Super Admin is the only role allowed on admin endpoints; roster additionally
permits a leader of the target team; skill profiles permit Support members.
This sweep mechanizes the contract matrix in contracts/api.md.

Feature 005 (research D2): the ticket-list visibility scope tests at the
bottom lock the additive leader team-scope and the unchanged 003 rules.
"""

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.category import Category
from tests.conftest import login_as, make_ticket
from tests.helpers import login, make_team, make_user

ADMIN_PATHS = [
    ("GET", "/api/teams", None),
    ("POST", "/api/teams", {"name": "New"}),
    ("GET", "/api/teams/1", None),
    ("PATCH", "/api/teams/1", {}),
    ("POST", "/api/teams/1/deactivate", None),
    ("POST", "/api/teams/1/reactivate", None),
    ("POST", "/api/teams/1/leaders", {"user_id": 1}),
    ("DELETE", "/api/teams/1/leaders/1", None),
    ("GET", "/api/users", None),
    ("POST", "/api/users", {
        "full_name": "X", "email": "x@example.com",
        "password": "long-enough-pass", "role": "team_member", "team_id": 1,
    }),
    ("GET", "/api/users/1", None),
    ("PATCH", "/api/users/1", {}),
    ("POST", "/api/users/1/reset-password", {"new_password": "whatever-long"}),
    ("POST", "/api/categories", {"name": "New category"}),
    ("PATCH", "/api/categories/1", {}),
    ("POST", "/api/categories/1/deactivate", None),
    ("POST", "/api/categories/1/reactivate", None),
]


@pytest.fixture
async def seeded(db: AsyncSession):
    team = await make_team(db, "PHP")
    leader = await make_user(db, email="lead@example.com", role="team_leader", team_id=team.id)
    from app.models.team_leader import TeamLeader

    db.add(TeamLeader(team_id=team.id, user_id=leader.id))  # leader actually leads PHP
    member = await make_user(db, email="mem@example.com", role="team_member", team_id=team.id)
    second_leader = await make_user(db, email="lead2@example.com", role="team_leader")
    await make_user(db, email="admin@example.com", role="super_admin")
    category = Category(
        name="Bug", description=None, needs_approval=True, is_active=True
    )
    db.add(category)
    await db.flush()
    await db.commit()
    return team, leader, member, second_leader, category


@pytest.mark.parametrize("method,path,body", ADMIN_PATHS)
async def test_admin_only_endpoints(
    client, seeded, method: str, path: str, body: dict | None
) -> None:
    team, leader, member, second_leader, category = seeded
    if "/api/teams/1/leaders/1" in path:
        path = path.replace(
            "/api/teams/1/leaders/1", f"/api/teams/{team.id}/leaders/{leader.id}"
        )
    elif "/api/teams/1" in path:
        path = path.replace("/api/teams/1", f"/api/teams/{team.id}")
    path = path.replace("/api/users/1", f"/api/users/{leader.id}")
    if "/api/categories/1" in path:
        path = path.replace("/api/categories/1", f"/api/categories/{category.id}")
    body = dict(body or {})
    if "team_id" in body:
        body["team_id"] = team.id
    if "user_id" in body:
        body["user_id"] = second_leader.id

    # Unauthenticated → 401 (FR-018).
    unauth = await client.request(method, path, json=body)
    assert unauth.status_code == 401, (method, path)

    # Non-admin roles → 403, no state change (FR-012).
    for email in ("lead@example.com", "mem@example.com"):
        await login(client, email)
        res = await client.request(method, path, json=body)
        assert res.status_code == 403, (email, method, path, res.status_code)

    # Super admin passes auth/role gates (200/201/204 — 404 impossible here).
    await login(client, "admin@example.com")
    ok = await client.request(method, path, json=body)
    assert ok.status_code in (200, 201, 204), (method, path, ok.status_code, ok.text)


async def test_roster_role_scoping(client, seeded, db) -> None:
    team, _leader, _member, _second, _category = seeded
    path = f"/api/teams/{team.id}/members"

    assert (await client.get(path)).status_code == 401

    await login(client, "mem@example.com")
    assert (await client.get(path)).status_code == 403

    await login(client, "lead@example.com")
    assert (await client.get(path)).status_code == 200  # leads this team

    # A leader of a different team is refused (FR-014).
    other = await make_team(db, "Java")
    outsider = await make_user(db, email="out@example.com", role="team_leader")
    from app.models.team_leader import TeamLeader

    db.add(TeamLeader(team_id=other.id, user_id=outsider.id))
    await db.commit()
    await login(client, "out@example.com")
    assert (await client.get(path)).status_code == 403

    await login(client, "admin@example.com")
    assert (await client.get(path)).status_code == 200


async def test_category_read_scoping(client, seeded) -> None:
    """Category reads are open to every signed-in role (FR-011); the
    inactive listing is admin-only — contracts/api.md matrix."""
    assert (await client.get("/api/categories")).status_code == 401

    for email in ("lead@example.com", "mem@example.com"):
        await login(client, email)
        assert (await client.get("/api/categories")).status_code == 200
        assert (
            await client.get("/api/categories", params={"include_inactive": True})
        ).status_code == 403

    await login(client, "admin@example.com")
    assert (await client.get("/api/categories")).status_code == 200
    assert (
        await client.get("/api/categories", params={"include_inactive": True})
    ).status_code == 200


async def test_skill_profile_role_scoping(client, seeded) -> None:
    team, _leader, member, _second, _category = seeded
    profile = {"skills": [{"name": "QA", "proficiency": "Intermediate"}], "years_experience": 2, "bio": "b"}

    assert (await client.get("/api/me/skill-profile")).status_code == 401

    for email in ("lead@example.com", "mem@example.com", "admin@example.com"):
        await login(client, email)
        # Feature 007: Any authenticated user can manage their own skill profile (FR-005).
        assert (await client.get("/api/me/skill-profile")).status_code == 200
        assert (await client.put("/api/me/skill-profile", json=profile)).status_code == 200
    _ = member


# --- Feature 005: shared-list visibility scope (research D2) -----------------


async def _seed_scope_tickets(client, db, ticket_env):
    """One ticket per actor whose visibility differs per role: raised by the
    Operations requester (led-team ticket), by a Support member, and by the
    Operations leader themselves."""
    t_requester = await make_ticket(
        db, ticket_env.requester, ticket_env.category_open,
        description="raised by requester",
    )
    t_support = await make_ticket(
        db, ticket_env.member_a, ticket_env.category_open,
        description="raised by support member",
    )
    t_leader = await make_ticket(
        db, ticket_env.other_leader, ticket_env.category_open,
        description="raised by ops leader",
    )
    await db.commit()
    return t_requester, t_support, t_leader


async def _listed_ticket_ids(client) -> set[int]:
    response = await client.get("/api/tickets")
    assert response.status_code == 200, response.text
    return {t["id"] for t in response.json()}


async def test_leader_sees_led_teams_raised_tickets(client, db, ticket_env) -> None:
    t_requester, t_support, t_leader = await _seed_scope_tickets(
        client, db, ticket_env
    )
    # A regular team_leader sees tickets raised by members of teams they
    # lead IN ADDITION to tickets they created (additive union, research D2).
    await login_as(client, db, ticket_env.other_leader)
    ids = await _listed_ticket_ids(client)
    assert t_requester.id in ids  # raised by a member of their led team
    assert t_leader.id in ids  # their own ticket
    assert t_support.id not in ids  # another team's ticket stays hidden


async def test_leader_scope_includes_assigned(client, db, ticket_env) -> None:
    t_requester, t_support, _ = await _seed_scope_tickets(client, db, ticket_env)
    # A ticket from outside the leader's teams is still visible once the
    # leader is assigned to it (the union's assigned branch).
    t_support.assigned_to = ticket_env.other_leader.id
    await db.commit()
    await login_as(client, db, ticket_env.other_leader)
    ids = await _listed_ticket_ids(client)
    assert t_support.id in ids


async def test_super_admin_sees_all_tickets(client, db, ticket_env) -> None:
    t_requester, t_support, t_leader = await _seed_scope_tickets(
        client, db, ticket_env
    )
    await login_as(client, db, ticket_env.admin)
    ids = await _listed_ticket_ids(client)
    assert {t_requester.id, t_support.id, t_leader.id} <= ids


async def test_support_leader_still_sees_all(client, db, ticket_env) -> None:
    """Regression lock: the 003 all-tickets rule for the Support Team Leader
    is unchanged by the feature-005 scope evolution."""
    t_requester, t_support, t_leader = await _seed_scope_tickets(
        client, db, ticket_env
    )
    await login_as(client, db, ticket_env.leader)
    ids = await _listed_ticket_ids(client)
    assert {t_requester.id, t_support.id, t_leader.id} <= ids


async def test_member_scope_unchanged(client, db, ticket_env) -> None:
    """Regression lock: a team_member sees created-or-assigned only — the
    003 scope is never narrowed nor widened by 005."""
    t_requester, t_support, t_leader = await _seed_scope_tickets(
        client, db, ticket_env
    )
    await login_as(client, db, ticket_env.member_a)
    ids = await _listed_ticket_ids(client)
    assert ids == {t_support.id}


async def test_leader_detail_and_history_consistency(client, db, ticket_env) -> None:
    """Regression lock: a team leader can open detail and history for tickets
    raised by their led team members, and receives 403 for out-of-scope tickets."""
    t_requester, t_support, t_leader = await _seed_scope_tickets(
        client, db, ticket_env
    )
    await login_as(client, db, ticket_env.other_leader)

    # 1. Detail on ticket raised by their team member -> 200
    res_detail = await client.get(f"/api/tickets/{t_requester.id}")
    assert res_detail.status_code == 200
    assert res_detail.json()["id"] == t_requester.id

    # 2. History on ticket raised by their team member -> 200
    res_hist = await client.get(f"/api/tickets/{t_requester.id}/history")
    assert res_hist.status_code == 200

    # 3. Detail on out-of-scope ticket (Support member's ticket) -> 403
    res_outside = await client.get(f"/api/tickets/{t_support.id}")
    assert res_outside.status_code == 403

    # 4. Status transition on ticket raised by their team member -> 200
    res_status = await client.post(
        f"/api/tickets/{t_requester.id}/status",
        json={"to_status": "in_progress"},
    )
    assert res_status.status_code == 200
    assert res_status.json()["status"] == "in_progress"
