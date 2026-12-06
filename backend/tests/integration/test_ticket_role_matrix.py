"""Role-matrix tests — the exhaustive checklist from contracts/api.md (SC-005).

Every action × role combination is asserted: zero successful wrong-role
actions across approve/reject, assign/reassign, and status change.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from tests.conftest import login_as, make_ticket  # noqa: F401 — fixture import


async def _pending_ticket(db: AsyncSession, env):
    ticket = await make_ticket(db, env.requester, env.category_approval)
    await db.commit()
    return ticket


async def _open_ticket(db: AsyncSession, env):
    ticket = await make_ticket(db, env.requester, env.category_open)
    await db.commit()
    return ticket


# --- Approve / Reject --------------------------------------------------------


async def test_approve_matrix(client, db, ticket_env) -> None:
    from tests.helpers import make_team, make_user
    from app.models.team_leader import TeamLeader

    # Super Admin is a full override: any ticket, any team (2026-11 amendment).
    ticket = await _pending_ticket(db, ticket_env)
    await login_as(client, db, ticket_env.admin)
    assert (await client.post(f"/api/tickets/{ticket.id}/approve")).status_code == 200

    # The Support Team Leader approves a fresh ticket of their own.
    ticket_sl = await _pending_ticket(db, ticket_env)
    await login_as(client, db, ticket_env.leader)
    assert (await client.post(f"/api/tickets/{ticket_sl.id}/approve")).status_code == 200

    # The creator's team leader (other_leader leads Operations) can approve.
    ticket2 = await _pending_ticket(db, ticket_env)
    await login_as(client, db, ticket_env.other_leader)
    assert (await client.post(f"/api/tickets/{ticket2.id}/approve")).status_code == 200

    # A leader of an unrelated team cannot approve.
    unrelated_team = await make_team(db, "Sales")
    unrelated_leader = await make_user(db, email="sales.lead.appr@example.com", role="team_leader")
    db.add(TeamLeader(team_id=unrelated_team.id, user_id=unrelated_leader.id))
    await db.commit()

    ticket3 = await _pending_ticket(db, ticket_env)
    await login_as(client, db, unrelated_leader)
    assert (await client.post(f"/api/tickets/{ticket3.id}/approve")).status_code == 403

    await login_as(client, db, ticket_env.member_a)
    assert (await client.post(f"/api/tickets/{ticket3.id}/approve")).status_code == 403

    await login_as(client, db, ticket_env.requester)
    assert (await client.post(f"/api/tickets/{ticket3.id}/approve")).status_code == 403


async def test_reject_matrix(client, db, ticket_env) -> None:
    from tests.helpers import make_team, make_user
    from app.models.team_leader import TeamLeader

    # Super Admin is a full override: any ticket, any team (2026-11 amendment).
    ticket = await _pending_ticket(db, ticket_env)
    await login_as(client, db, ticket_env.admin)
    assert (
        await client.post(f"/api/tickets/{ticket.id}/reject", json={})
    ).status_code == 200

    # The Support Team Leader rejects a fresh ticket of their own.
    ticket_sl = await _pending_ticket(db, ticket_env)
    await login_as(client, db, ticket_env.leader)
    assert (
        await client.post(f"/api/tickets/{ticket_sl.id}/reject", json={"reason": "no"})
    ).status_code == 200

    # The creator's team leader (other_leader leads Operations) can reject.
    ticket2 = await _pending_ticket(db, ticket_env)
    await login_as(client, db, ticket_env.other_leader)
    assert (
        await client.post(f"/api/tickets/{ticket2.id}/reject", json={"reason": "team lead reject"})
    ).status_code == 200

    # A leader of an unrelated team cannot reject.
    unrelated_team = await make_team(db, "Marketing")
    unrelated_leader = await make_user(db, email="mktg.lead.rej@example.com", role="team_leader")
    db.add(TeamLeader(team_id=unrelated_team.id, user_id=unrelated_leader.id))
    await db.commit()

    ticket3 = await _pending_ticket(db, ticket_env)
    await login_as(client, db, unrelated_leader)
    assert (
        await client.post(f"/api/tickets/{ticket3.id}/reject", json={})
    ).status_code == 403

    await login_as(client, db, ticket_env.member_a)
    assert (
        await client.post(f"/api/tickets/{ticket3.id}/reject", json={})
    ).status_code == 403

    await login_as(client, db, ticket_env.requester)
    assert (
        await client.post(f"/api/tickets/{ticket3.id}/reject", json={})
    ).status_code == 403


async def test_super_admin_override_needs_no_config(client, db, ticket_env) -> None:
    """2026-11 amendment: Super Admin decides ANY ticket even when the
    approval workflow is unconfigured — the no-active-Support-leader 409
    must not fire for the super_admin override."""
    from tests.helpers import make_team, make_user

    # An isolated team with no leader at all: _resolve_approvers is empty and
    # the creator's team has no leader, so only the override can decide this.
    lonely = await make_team(db, "Isolated")
    lonely_requester = await make_user(
        db, email="lonely.requester@example.com", team_id=lonely.id
    )
    ticket = await make_ticket(db, lonely_requester, ticket_env.category_approval)
    await db.commit()

    await login_as(client, db, ticket_env.admin)
    response = await client.post(f"/api/tickets/{ticket.id}/approve")
    assert response.status_code == 200
    assert response.json()["status"] == "open"


# --- Assign / Reassign -------------------------------------------------------


async def test_assign_matrix(client, db, ticket_env) -> None:
    ticket = await _open_ticket(db, ticket_env)

    # Support member ✖ / other member ✖ / other team_leader ✖.
    for role_user in (ticket_env.member_a, ticket_env.requester, ticket_env.other_leader):
        await login_as(client, db, role_user)
        assert (
            await client.post(
                f"/api/tickets/{ticket.id}/assign",
                json={"assignee_id": ticket_env.member_a.id},
            )
        ).status_code == 403

    # super_admin ✔.
    await login_as(client, db, ticket_env.admin)
    assert (
        await client.post(
            f"/api/tickets/{ticket.id}/assign",
            json={"assignee_id": ticket_env.member_a.id},
        )
    ).status_code == 200

    # Support Team Leader ✔ (reassign to B).
    await login_as(client, db, ticket_env.leader)
    assert (
        await client.post(
            f"/api/tickets/{ticket.id}/assign",
            json={"assignee_id": ticket_env.member_b.id},
        )
    ).status_code == 200


# --- Status change -----------------------------------------------------------


async def test_status_change_matrix(client, db, ticket_env) -> None:
    from tests.conftest import make_ticket as _make

    def _new():
        return _make(db, ticket_env.requester, ticket_env.category_open)

    # Assigned to member A: member A ✔, member B ✖, creator ✖ (not assigned),
    # Support leader ✖ (not assigned), super_admin ✔ any ticket.
    ticket = await _new()
    ticket.assigned_to = ticket_env.member_a.id
    await db.commit()

    await login_as(client, db, ticket_env.member_a)
    assert (
        await client.post(
            f"/api/tickets/{ticket.id}/status", json={"to_status": "in_progress"}
        )
    ).status_code == 200

    ticket2 = await _new()
    ticket2.assigned_to = ticket_env.member_a.id
    await db.commit()
    await login_as(client, db, ticket_env.member_b)
    assert (
        await client.post(
            f"/api/tickets/{ticket2.id}/status", json={"to_status": "in_progress"}
        )
    ).status_code == 403

    await login_as(client, db, ticket_env.requester)
    assert (
        await client.post(
            f"/api/tickets/{ticket2.id}/status", json={"to_status": "in_progress"}
        )
    ).status_code == 403

    await login_as(client, db, ticket_env.leader)
    assert (
        await client.post(
            f"/api/tickets/{ticket2.id}/status", json={"to_status": "in_progress"}
        )
    ).status_code == 403

    await login_as(client, db, ticket_env.admin)
    assert (
        await client.post(
            f"/api/tickets/{ticket2.id}/status", json={"to_status": "in_progress"}
        )
    ).status_code == 200
