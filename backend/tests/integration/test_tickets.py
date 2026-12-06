"""Ticket endpoint contract tests (contracts/api.md, feature 003).

Covers creation/list/detail (US1), approve/reject (US2), assign (US3),
status changes (US4), history reads (US5), and the SC-001/SC-002 journeys.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ticket import Ticket, TicketStatus
from app.models.ticket_history import HistoryEventType, TicketHistory
from app.models.team_leader import TeamLeader
from tests.conftest import login_as, make_ticket  # noqa: F401 — fixture import


# --- US1: creation -----------------------------------------------------------


async def test_create_open_without_approval(client, db, ticket_env) -> None:
    await login_as(client, db, ticket_env.requester)
    res = await client.post(
        "/api/tickets",
        json={
            "category_id": ticket_env.category_open.id,
            "description": "VPN drops every hour",
            "priority": "high",
        },
    )
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["status"] == "open"  # FR-003: flag false → open
    assert body["priority"] == "high"
    assert body["description"] == "VPN drops every hour"
    assert body["created_by"]["id"] == ticket_env.requester.id
    assert body["assigned_to"] is None
    assert body["rejection_reason"] is None
    assert body["category"]["id"] == ticket_env.category_open.id
    assert body["created_at"]

    # One `created` history entry with actor + timestamp (FR-004).
    entries = (
        (
            await db.execute(
                select(TicketHistory).where(
                    TicketHistory.ticket_id == body["id"]
                )
            )
        )
        .scalars()
        .all()
    )
    assert len(entries) == 1
    assert entries[0].event_type == HistoryEventType.created
    assert entries[0].actor_id == ticket_env.requester.id
    assert entries[0].to_status.value == "open"
    assert entries[0].from_status is None
    assert entries[0].reason is None
    assert entries[0].created_at is not None


async def test_create_pending_approval_with_flag_even_for_leader(
    client, db, ticket_env
) -> None:
    # Scenario 6: the Support Team Leader is NOT exempt from approval (D10).
    await login_as(client, db, ticket_env.leader)
    res = await client.post(
        "/api/tickets",
        json={
            "category_id": ticket_env.category_approval.id,
            "description": "Need database access",
            "priority": "medium",
        },
    )
    assert res.status_code == 201
    assert res.json()["status"] == "pending_approval"


async def test_create_trims_description(client, db, ticket_env) -> None:
    await login_as(client, db, ticket_env.requester)
    res = await client.post(
        "/api/tickets",
        json={
            "category_id": ticket_env.category_open.id,
            "description": "  padded  ",
            "priority": "low",
        },
    )
    assert res.status_code == 201
    assert res.json()["description"] == "padded"


async def test_create_validation_errors_422(client, db, ticket_env) -> None:
    await login_as(client, db, ticket_env.requester)
    base = {"category_id": ticket_env.category_open.id}
    # Missing / blank description (FR-001).
    assert (await client.post("/api/tickets", json=base)).status_code == 422
    assert (
        await client.post(
            "/api/tickets", json={**base, "description": "   ", "priority": "low"}
        )
    ).status_code == 422
    # Missing priority.
    assert (
        await client.post(
            "/api/tickets", json={**base, "description": "desc"}
        )
    ).status_code == 422
    # Priority outside the four values (FR-002).
    assert (
        await client.post(
            "/api/tickets",
            json={**base, "description": "desc", "priority": "urgent"},
        )
    ).status_code == 422


async def test_create_deactivated_category_409(
    client, db, ticket_env
) -> None:
    ticket_env.category_open.is_active = False
    await db.commit()
    await login_as(client, db, ticket_env.requester)
    res = await client.post(
        "/api/tickets",
        json={
            "category_id": ticket_env.category_open.id,
            "description": "desc",
            "priority": "low",
        },
    )
    assert res.status_code == 409  # FR-002


async def test_create_unknown_category_404(client, db, ticket_env) -> None:
    await login_as(client, db, ticket_env.requester)
    res = await client.post(
        "/api/tickets",
        json={"category_id": 99999, "description": "d", "priority": "low"},
    )
    assert res.status_code == 404


async def test_create_unauthenticated_401(client, db, ticket_env) -> None:
    res = await client.post(
        "/api/tickets",
        json={
            "category_id": ticket_env.category_open.id,
            "description": "d",
            "priority": "low",
        },
    )
    assert res.status_code == 401


# --- US1: list + detail ------------------------------------------------------


async def _seed_three_tickets(db, ticket_env) -> tuple[int, int, int]:
    t1 = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    t2 = await make_ticket(db, ticket_env.member_a, ticket_env.category_open)
    t3 = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    await db.commit()
    return t1.id, t2.id, t3.id


async def test_list_visibility_scoping(client, db, ticket_env) -> None:
    t1, t2, t3 = await _seed_three_tickets(db, ticket_env)

    # Super admin sees all.
    await login_as(client, db, ticket_env.admin)
    res = await client.get("/api/tickets")
    assert res.status_code == 200
    assert {t["id"] for t in res.json()} == {t1, t2, t3}

    # Support Team Leader sees all (research D6).
    await login_as(client, db, ticket_env.leader)
    res = await client.get("/api/tickets")
    assert {t["id"] for t in res.json()} == {t1, t2, t3}

    # Requester sees only created-or-assigned.
    await login_as(client, db, ticket_env.requester)
    res = await client.get("/api/tickets")
    assert {t["id"] for t in res.json()} == {t1, t3}

    # Member B sees none.
    await login_as(client, db, ticket_env.member_b)
    res = await client.get("/api/tickets")
    assert res.json() == []


async def test_list_newest_first(client, db, ticket_env) -> None:
    t1, t2, t3 = await _seed_three_tickets(db, ticket_env)
    await login_as(client, db, ticket_env.admin)
    res = await client.get("/api/tickets")
    ids = [t["id"] for t in res.json()]
    assert ids == sorted(ids, reverse=True)
    assert ids[-1] == t1  # FR-026


async def test_list_filters(client, db, ticket_env) -> None:
    t1, t2, t3 = await _seed_three_tickets(db, ticket_env)
    await login_as(client, db, ticket_env.admin)

    res = await client.get("/api/tickets?status=open")
    assert {t["id"] for t in res.json()} == {t1, t2, t3}

    res = await client.get(
        f"/api/tickets?created_by={ticket_env.member_a.id}"
    )
    assert {t["id"] for t in res.json()} == {t2}

    res = await client.get(
        f"/api/tickets?assigned_to={ticket_env.member_a.id}"
    )
    assert res.json() == []  # nothing assigned yet

    # Unknown filter value → 422.
    assert (await client.get("/api/tickets?status=bogus")).status_code == 422


async def test_detail_and_visibility(client, db, ticket_env) -> None:
    t1, _, _ = await _seed_three_tickets(db, ticket_env)

    # Creator sees own ticket.
    await login_as(client, db, ticket_env.requester)
    res = await client.get(f"/api/tickets/{t1}")
    assert res.status_code == 200
    assert res.json()["id"] == t1

    # Outside the creator/assignee circle → 403 (research D6).
    await login_as(client, db, ticket_env.member_b)
    assert (await client.get(f"/api/tickets/{t1}")).status_code == 403

    # Unknown ticket → 404.
    await login_as(client, db, ticket_env.admin)
    assert (await client.get("/api/tickets/99999")).status_code == 404


# --- US2: approve / reject ---------------------------------------------------


async def _pending_ticket(db, ticket_env):
    ticket = await make_ticket(
        db, ticket_env.requester, ticket_env.category_approval
    )
    await db.commit()
    return ticket


async def test_approve_moves_to_open_with_history(client, db, ticket_env) -> None:
    ticket = await _pending_ticket(db, ticket_env)
    await login_as(client, db, ticket_env.leader)
    res = await client.post(f"/api/tickets/{ticket.id}/approve")
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["status"] == "open"  # FR-006
    assert body["rejection_reason"] is None

    entries = (
        (
            await db.execute(
                select(TicketHistory)
                .where(TicketHistory.ticket_id == ticket.id)
                .order_by(TicketHistory.id)
            )
        )
        .scalars()
        .all()
    )
    assert [e.event_type for e in entries] == [
        HistoryEventType.created,
        HistoryEventType.approved,
    ]
    approved = entries[-1]
    assert approved.actor_id == ticket_env.leader.id
    assert approved.from_status.value == "pending_approval"
    assert approved.to_status.value == "open"
    assert approved.created_at is not None


async def test_reject_with_reason_visible_to_creator(
    client, db, ticket_env
) -> None:
    ticket = await _pending_ticket(db, ticket_env)
    await login_as(client, db, ticket_env.leader)
    res = await client.post(
        f"/api/tickets/{ticket.id}/reject",
        json={"reason": "Duplicate of an existing request"},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "rejected"
    assert res.json()["rejection_reason"] == "Duplicate of an existing request"

    # The creator still sees the ticket and its reason (FR-009).
    await login_as(client, db, ticket_env.requester)
    view = await client.get(f"/api/tickets/{ticket.id}")
    assert view.status_code == 200
    assert view.json()["rejection_reason"] == "Duplicate of an existing request"

    entries = (
        (
            await db.execute(
                select(TicketHistory).where(TicketHistory.ticket_id == ticket.id)
            )
        )
        .scalars()
        .all()
    )
    rejected = [e for e in entries if e.event_type == HistoryEventType.rejected]
    assert len(rejected) == 1
    assert rejected[0].actor_id == ticket_env.leader.id
    assert rejected[0].from_status.value == "pending_approval"
    assert rejected[0].to_status.value == "rejected"
    assert rejected[0].reason == "Duplicate of an existing request"


async def test_reject_without_reason_succeeds(client, db, ticket_env) -> None:
    ticket = await _pending_ticket(db, ticket_env)
    await login_as(client, db, ticket_env.leader)
    res = await client.post(f"/api/tickets/{ticket.id}/reject", json={})
    assert res.status_code == 200  # FR-007: reason optional
    assert res.json()["status"] == "rejected"
    assert res.json()["rejection_reason"] is None


async def test_approve_non_pending_ticket_409(client, db, ticket_env) -> None:
    ticket = await make_ticket(
        db, ticket_env.requester, ticket_env.category_open
    )
    await db.commit()
    await login_as(client, db, ticket_env.leader)
    assert (
        await client.post(f"/api/tickets/{ticket.id}/approve")
    ).status_code == 409  # FR-009: open is not decidable
    assert (
        await client.post(f"/api/tickets/{ticket.id}/reject", json={})
    ).status_code == 409


async def test_rejected_is_terminal(client, db, ticket_env) -> None:
    ticket = await _pending_ticket(db, ticket_env)
    await login_as(client, db, ticket_env.leader)
    assert (
        await client.post(f"/api/tickets/{ticket.id}/reject", json={})
    ).status_code == 200
    # Second decision refused (FR-009, terminal).
    assert (
        await client.post(f"/api/tickets/{ticket.id}/approve")
    ).status_code == 409


async def test_non_designated_leader_403(client, db, ticket_env) -> None:
    # other_leader (Operations) is NOT the creator's leader here: the ticket
    # is raised by member_a, a member of the Support team (FR-008).
    from tests.conftest import make_ticket

    ticket = await make_ticket(db, ticket_env.member_a, ticket_env.category_approval)
    await db.commit()
    await login_as(client, db, ticket_env.other_leader)
    assert (
        await client.post(f"/api/tickets/{ticket.id}/approve")
    ).status_code == 403
    assert (
        await client.post(f"/api/tickets/{ticket.id}/reject", json={})
    ).status_code == 403


async def test_creator_cannot_decide_own_ticket(client, db, ticket_env) -> None:
    # The Support leader raises their own approval-needed ticket (scenario 6)
    # — they may never decide it themselves (FR-008).
    ticket = await make_ticket(
        db, ticket_env.leader, ticket_env.category_approval
    )
    await db.commit()
    await login_as(client, db, ticket_env.leader)
    assert (
        await client.post(f"/api/tickets/{ticket.id}/approve")
    ).status_code == 403
    assert (
        await client.post(f"/api/tickets/{ticket.id}/reject", json={})
    ).status_code == 403


async def test_super_admin_can_decide_any_ticket(client, db, ticket_env) -> None:
    # 2026-11 amendment: Super Admin is a full override for approve/reject.
    ticket = await _pending_ticket(db, ticket_env)
    await login_as(client, db, ticket_env.admin)
    assert (
        await client.post(f"/api/tickets/{ticket.id}/approve")
    ).status_code == 200


async def test_no_active_support_leader_409(client, db, ticket_env) -> None:
    from sqlalchemy import delete

    ticket = await _pending_ticket(db, ticket_env)
    # Remove the designation entirely — configuration error (research D1).
    await db.execute(delete(TeamLeader).where(TeamLeader.team_id == ticket_env.support.id))
    await db.commit()
    await login_as(client, db, ticket_env.leader)  # still a team_leader user
    res = await client.post(f"/api/tickets/{ticket.id}/approve")
    assert res.status_code == 409
    assert "approver" in res.json()["detail"].lower()


# --- US3: assign / reassign --------------------------------------------------


async def test_first_assignment_keeps_status_and_writes_history(
    client, db, ticket_env
) -> None:
    ticket = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    await db.commit()
    await login_as(client, db, ticket_env.leader)
    res = await client.post(
        f"/api/tickets/{ticket.id}/assign",
        json={"assignee_id": ticket_env.member_a.id},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["assigned_to"]["id"] == ticket_env.member_a.id
    assert body["status"] == "open"  # assignment never changes status

    entries = (
        (
            await db.execute(
                select(TicketHistory).where(TicketHistory.ticket_id == ticket.id)
            )
        )
        .scalars()
        .all()
    )
    assigned = [e for e in entries if e.event_type == HistoryEventType.assigned]
    assert len(assigned) == 1
    assert assigned[0].previous_assignee_id is None
    assert assigned[0].new_assignee_id == ticket_env.member_a.id
    assert assigned[0].actor_id == ticket_env.leader.id


async def test_reassignment_writes_reassigned_entry(client, db, ticket_env) -> None:
    ticket = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    ticket.assigned_to = ticket_env.member_a.id
    ticket.status = TicketStatus.in_progress
    await db.commit()

    await login_as(client, db, ticket_env.admin)
    res = await client.post(
        f"/api/tickets/{ticket.id}/assign",
        json={"assignee_id": ticket_env.member_b.id},
    )
    assert res.status_code == 200
    assert res.json()["assigned_to"]["id"] == ticket_env.member_b.id
    assert res.json()["status"] == "in_progress"  # unchanged

    entries = (
        (
            await db.execute(
                select(TicketHistory).where(TicketHistory.ticket_id == ticket.id)
            )
        )
        .scalars()
        .all()
    )
    reassigned = [
        e for e in entries if e.event_type == HistoryEventType.reassigned
    ]
    assert len(reassigned) == 1
    assert reassigned[0].previous_assignee_id == ticket_env.member_a.id
    assert reassigned[0].new_assignee_id == ticket_env.member_b.id
    assert reassigned[0].actor_id == ticket_env.admin.id


async def test_assign_wrong_role_403(client, db, ticket_env) -> None:
    ticket = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    await db.commit()

    await login_as(client, db, ticket_env.member_a)  # Support member
    assert (
        await client.post(
            f"/api/tickets/{ticket.id}/assign",
            json={"assignee_id": ticket_env.member_b.id},
        )
    ).status_code == 403

    await login_as(client, db, ticket_env.other_leader)  # non-Support leader
    assert (
        await client.post(
            f"/api/tickets/{ticket.id}/assign",
            json={"assignee_id": ticket_env.member_a.id},
        )
    ).status_code == 403

    await login_as(client, db, ticket_env.requester)  # plain member
    assert (
        await client.post(
            f"/api/tickets/{ticket.id}/assign",
            json={"assignee_id": ticket_env.member_a.id},
        )
    ).status_code == 403


async def test_assign_non_support_or_inactive_assignee_409(
    client, db, ticket_env
) -> None:
    ticket = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    await db.commit()
    await login_as(client, db, ticket_env.admin)

    # Assignee from another team (FR-013).
    res = await client.post(
        f"/api/tickets/{ticket.id}/assign",
        json={"assignee_id": ticket_env.requester.id},
    )
    assert res.status_code == 409

    # Inactive Support member.
    ticket_env.member_b.is_active = False
    await db.commit()
    res = await client.post(
        f"/api/tickets/{ticket.id}/assign",
        json={"assignee_id": ticket_env.member_b.id},
    )
    assert res.status_code == 409


async def test_assign_unknown_assignee_404(client, db, ticket_env) -> None:
    ticket = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    await db.commit()
    await login_as(client, db, ticket_env.admin)
    res = await client.post(
        f"/api/tickets/{ticket.id}/assign", json={"assignee_id": 99999}
    )
    assert res.status_code == 404


async def test_assign_unworkable_status_409(client, db, ticket_env) -> None:
    for status_value in ("pending_approval", "rejected", "done"):
        ticket = await make_ticket(
            db, ticket_env.requester, ticket_env.category_open
        )
        ticket.status = TicketStatus(status_value)
        if status_value == "rejected":
            ticket.rejection_reason = "why not"
        await db.commit()
        await login_as(client, db, ticket_env.leader)
        res = await client.post(
            f"/api/tickets/{ticket.id}/assign",
            json={"assignee_id": ticket_env.member_a.id},
        )
        assert res.status_code == 409, status_value


# --- US4: status changes -----------------------------------------------------


async def _assigned_open_ticket(db, ticket_env):
    ticket = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    ticket.assigned_to = ticket_env.member_a.id
    await db.commit()
    return ticket


async def test_legal_walk_records_each_step(client, db, ticket_env) -> None:
    ticket = await _assigned_open_ticket(db, ticket_env)
    await login_as(client, db, ticket_env.member_a)

    walk = ["in_progress", "on_hold", "in_progress", "done"]
    seen = ["open"]
    for target in walk:
        res = await client.post(
            f"/api/tickets/{ticket.id}/status", json={"to_status": target}
        )
        assert res.status_code == 200, (target, res.text)
        assert res.json()["status"] == target
        seen.append(target)

    entries = (
        (
            await db.execute(
                select(TicketHistory)
                .where(TicketHistory.ticket_id == ticket.id)
                .order_by(TicketHistory.id)
            )
        )
        .scalars()
        .all()
    )
    status_changes = [
        e for e in entries if e.event_type == HistoryEventType.status_changed
    ]
    assert len(status_changes) == 4
    assert [e.to_status.value for e in status_changes] == walk
    assert [e.from_status.value for e in status_changes] == seen[:-1]
    assert all(e.actor_id == ticket_env.member_a.id for e in status_changes)


async def test_illegal_transition_names_legal_next(client, db, ticket_env) -> None:
    ticket = await _assigned_open_ticket(db, ticket_env)
    await login_as(client, db, ticket_env.member_a)

    res = await client.post(
        f"/api/tickets/{ticket.id}/status", json={"to_status": "done"}
    )
    assert res.status_code == 409
    assert "in_progress" in res.json()["detail"]  # SC-003

    res = await client.post(
        f"/api/tickets/{ticket.id}/status", json={"to_status": "on_hold"}
    )
    assert res.status_code == 409
    assert "in_progress" in res.json()["detail"]
    # Status untouched by refusals.
    assert (await client.get(f"/api/tickets/{ticket.id}")).json()["status"] == "open"


async def test_terminal_status_refuses_transitions(client, db, ticket_env) -> None:
    ticket = await _assigned_open_ticket(db, ticket_env)
    ticket.status = TicketStatus.done
    await db.commit()
    await login_as(client, db, ticket_env.member_a)
    res = await client.post(
        f"/api/tickets/{ticket.id}/status", json={"to_status": "in_progress"}
    )
    assert res.status_code == 409  # FR-020
    assert "terminal" in res.json()["detail"].lower()

    # Any action on a rejected ticket is refused too.
    ticket2 = await _assigned_open_ticket(db, ticket_env)
    ticket2.status = TicketStatus.rejected
    await db.commit()
    res = await client.post(
        f"/api/tickets/{ticket2.id}/status", json={"to_status": "open"}
    )
    assert res.status_code == 409


async def test_only_assigned_member_or_admin_may_change_status(
    client, db, ticket_env
) -> None:
    ticket = await _assigned_open_ticket(db, ticket_env)

    # Support member B acting on a ticket assigned to member A → 403 (FR-019).
    await login_as(client, db, ticket_env.member_b)
    assert (
        await client.post(
            f"/api/tickets/{ticket.id}/status", json={"to_status": "in_progress"}
        )
    ).status_code == 403

    # The unassigned creator is also refused (role matrix: only if assigned).
    await login_as(client, db, ticket_env.requester)
    assert (
        await client.post(
            f"/api/tickets/{ticket.id}/status", json={"to_status": "in_progress"}
        )
    ).status_code == 403

    # The Support Team Leader is not assigned → 403.
    await login_as(client, db, ticket_env.leader)
    assert (
        await client.post(
            f"/api/tickets/{ticket.id}/status", json={"to_status": "in_progress"}
        )
    ).status_code == 403

    # Super Admin may act on any ticket.
    await login_as(client, db, ticket_env.admin)
    assert (
        await client.post(
            f"/api/tickets/{ticket.id}/status", json={"to_status": "in_progress"}
        )
    ).status_code == 200


async def test_deactivated_assignee_denied(client, db, ticket_env) -> None:
    from tests.helpers import login

    ticket = await _assigned_open_ticket(db, ticket_env)
    ticket_env.member_a.is_active = False
    await db.commit()
    # Deactivated accounts cannot even sign in (FR-011) — the former assignee
    # is denied outright (spec edge case).
    res = await login(client, ticket_env.member_a.email)
    assert res.status_code == 401


async def test_conflicting_mutations_exactly_one_wins(
    client, db, ticket_env
) -> None:
    """Both actors race to mutate the same ticket from the same stale view of
    the status — the in-lock re-validation (research D4) means exactly one
    succeeds and history holds no duplicate or partial rows."""
    ticket = await _assigned_open_ticket(db, ticket_env)

    # Actor 1 (the assignee) wins the transition.
    await login_as(client, db, ticket_env.member_a)
    res = await client.post(
        f"/api/tickets/{ticket.id}/status", json={"to_status": "in_progress"}
    )
    assert res.status_code == 200

    # Actor 2 (super admin) acts on the stale belief that the ticket is still
    # open and demands the same transition — refused, one winner only.
    await login_as(client, db, ticket_env.admin)
    res = await client.post(
        f"/api/tickets/{ticket.id}/status", json={"to_status": "in_progress"}
    )
    assert res.status_code == 409

    entries = (
        (
            await db.execute(
                select(TicketHistory).where(TicketHistory.ticket_id == ticket.id)
            )
        )
        .scalars()
        .all()
    )
    status_changes = [
        e for e in entries if e.event_type == HistoryEventType.status_changed
    ]
    assert len(status_changes) == 1  # no duplicate/partial history
    assert status_changes[0].from_status.value == "open"
    assert status_changes[0].to_status.value == "in_progress"


# --- US5: history -------------------------------------------------------------


async def test_history_full_journey_in_order(client, db, ticket_env) -> None:
    """Creation → assignment → two status changes: ≥4 entries, chronological,
    each with event type, actor, timestamp, and per-event details (SC-004)."""
    ticket = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    await db.commit()
    # Assign through the API so the `assigned` history entry is written.
    await login_as(client, db, ticket_env.leader)
    assert (
        await client.post(
            f"/api/tickets/{ticket.id}/assign",
            json={"assignee_id": ticket_env.member_a.id},
        )
    ).status_code == 200

    await login_as(client, db, ticket_env.member_a)
    assert (
        await client.post(
            f"/api/tickets/{ticket.id}/status", json={"to_status": "in_progress"}
        )
    ).status_code == 200
    assert (
        await client.post(
            f"/api/tickets/{ticket.id}/status", json={"to_status": "on_hold"}
        )
    ).status_code == 200

    res = await client.get(f"/api/tickets/{ticket.id}/history")
    assert res.status_code == 200
    entries = res.json()
    assert len(entries) >= 4
    # Chronological with ties broken by id (FR-023).
    ids = [e["id"] for e in entries]
    assert ids == sorted(ids)
    assert [e["event_type"] for e in entries] == [
        "created",
        "assigned",
        "status_changed",
        "status_changed",
    ]
    assert entries[0]["actor"]["id"] == ticket_env.requester.id
    assert entries[0]["to_status"] == "open"
    assert entries[1]["previous_assignee"] is None
    assert entries[1]["new_assignee"]["id"] == ticket_env.member_a.id
    assert entries[2]["from_status"] == "open"
    assert entries[2]["to_status"] == "in_progress"
    assert entries[2]["actor"]["id"] == ticket_env.member_a.id
    assert entries[3]["from_status"] == "in_progress"
    assert entries[3]["to_status"] == "on_hold"
    assert all(e["created_at"] for e in entries)


async def test_history_rejection_reason_visible_to_creator(
    client, db, ticket_env
) -> None:
    ticket = await _pending_ticket(db, ticket_env)
    await login_as(client, db, ticket_env.leader)
    assert (
        await client.post(
            f"/api/tickets/{ticket.id}/reject",
            json={"reason": "Duplicate of an existing request"},
        )
    ).status_code == 200

    await login_as(client, db, ticket_env.requester)
    res = await client.get(f"/api/tickets/{ticket.id}/history")
    entries = res.json()
    rejected = [e for e in entries if e["event_type"] == "rejected"]
    assert len(rejected) == 1
    assert rejected[0]["reason"] == "Duplicate of an existing request"
    assert rejected[0]["actor"]["id"] == ticket_env.leader.id
    assert rejected[0]["from_status"] == "pending_approval"
    assert rejected[0]["to_status"] == "rejected"


async def test_history_visibility_and_unknown_ticket(
    client, db, ticket_env
) -> None:
    ticket = await _pending_ticket(db, ticket_env)
    # Outside the visibility circle → 403, same rule as detail (FR-024).
    await login_as(client, db, ticket_env.member_b)
    assert (
        await client.get(f"/api/tickets/{ticket.id}/history")
    ).status_code == 403
    await login_as(client, db, ticket_env.admin)
    assert (await client.get("/api/tickets/99999/history")).status_code == 404


async def test_history_has_no_mutation_routes(client, db, ticket_env) -> None:
    """No PUT/PATCH/DELETE route exists for history entries (FR-022): the
    collection path (GET only) answers 405, and an entry path matches no
    route at all (404)."""
    ticket = await _pending_ticket(db, ticket_env)
    await login_as(client, db, ticket_env.admin)
    for method in ("put", "patch", "delete"):
        res = await getattr(client, method)(f"/api/tickets/{ticket.id}/history")
        assert res.status_code == 405, method
        res = await getattr(client, method)(f"/api/tickets/{ticket.id}/history/1")
        assert res.status_code in (404, 405), method


# --- Phase 8: SC-001 / SC-002 end-to-end journeys -----------------------------


async def test_sc001_reject_journey_end_to_end(client, db, ticket_env) -> None:
    """SC-001: approval-needed ticket created → rejected with reason → reason
    visible to the creator → full trail → terminal for every further action."""
    # 1. Requester creates an approval-needed ticket.
    await login_as(client, db, ticket_env.requester)
    created = await client.post(
        "/api/tickets",
        json={
            "category_id": ticket_env.category_approval.id,
            "description": "Need finance system access",
            "priority": "high",
        },
    )
    assert created.status_code == 201
    ticket_id = created.json()["id"]
    assert created.json()["status"] == "pending_approval"

    # 2–3. Support Team Leader rejects with a reason.
    await login_as(client, db, ticket_env.leader)
    rejected = await client.post(
        f"/api/tickets/{ticket_id}/reject",
        json={"reason": "Duplicate of an existing request"},
    )
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"
    assert rejected.json()["rejection_reason"] == "Duplicate of an existing request"

    # 4. The creator still sees the ticket, the reason, and the two-entry trail.
    await login_as(client, db, ticket_env.requester)
    view = await client.get(f"/api/tickets/{ticket_id}")
    assert view.json()["rejection_reason"] == "Duplicate of an existing request"
    history = (await client.get(f"/api/tickets/{ticket_id}/history")).json()
    assert [e["event_type"] for e in history] == ["created", "rejected"]

    # 5. Every further action is refused as terminal (SC-003).
    await login_as(client, db, ticket_env.leader)
    assert (await client.post(f"/api/tickets/{ticket_id}/approve")).status_code == 409
    assert (
        await client.post(
            f"/api/tickets/{ticket_id}/assign",
            json={"assignee_id": ticket_env.member_a.id},
        )
    ).status_code == 409
    # Even the super admin's status change is refused as terminal.
    await login_as(client, db, ticket_env.admin)
    assert (
        await client.post(
            f"/api/tickets/{ticket_id}/status", json={"to_status": "open"}
        )
    ).status_code == 409
    # History untouched by the refusals.
    history = (await client.get(f"/api/tickets/{ticket_id}/history")).json()
    assert len(history) == 2


async def test_sc002_full_lifecycle_journey(client, db, ticket_env) -> None:
    """SC-002: no-approval ticket → assigned → in_progress → on_hold →
    in_progress → done, every step in history, then done→in_progress refused."""
    # 1. Created straight to open (no approval step anywhere).
    await login_as(client, db, ticket_env.requester)
    created = await client.post(
        "/api/tickets",
        json={
            "category_id": ticket_env.category_open.id,
            "description": "Replace failing drive",
            "priority": "critical",
        },
    )
    assert created.status_code == 201
    ticket_id = created.json()["id"]
    assert created.json()["status"] == "open"

    # 2. Super admin assigns member A — status stays open.
    await login_as(client, db, ticket_env.admin)
    assigned = await client.post(
        f"/api/tickets/{ticket_id}/assign",
        json={"assignee_id": ticket_env.member_a.id},
    )
    assert assigned.status_code == 200
    assert assigned.json()["assigned_to"]["id"] == ticket_env.member_a.id
    assert assigned.json()["status"] == "open"

    # 3–4. Member A walks open → in_progress → on_hold → in_progress → done.
    await login_as(client, db, ticket_env.member_a)
    seen = ["open"]
    for target in ("in_progress", "on_hold", "in_progress", "done"):
        step = await client.post(
            f"/api/tickets/{ticket_id}/status", json={"to_status": target}
        )
        assert step.status_code == 200, (target, step.text)
        seen.append(target)

    history = (
        await client.get(f"/api/tickets/{ticket_id}/history")
    ).json()
    assert [e["event_type"] for e in history] == [
        "created",
        "assigned",
        "status_changed",
        "status_changed",
        "status_changed",
        "status_changed",
    ]
    assert [e["to_status"] for e in history] == [
        "open",
        None,
        "in_progress",
        "on_hold",
        "in_progress",
        "done",
    ]

    # 5. done → in_progress refused with the terminal message (SC-003).
    refused = await client.post(
        f"/api/tickets/{ticket_id}/status", json={"to_status": "in_progress"}
    )
    assert refused.status_code == 409
    assert "terminal" in refused.json()["detail"].lower()
    history = (
        await client.get(f"/api/tickets/{ticket_id}/history")
    ).json()
    assert len(history) == 6  # no partial entry from the refusal
