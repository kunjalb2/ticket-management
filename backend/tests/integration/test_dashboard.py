"""Dashboard endpoint tests — per-role scoping + aggregates (feature 005).

Sections are tested per user story: super_admin (US1), team_leader (US2),
support_member (US3), team_member (US4).
"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.ticket import RejectRequest, StatusChangeRequest
from app.services import ticket_service
from tests.conftest import login_as, make_ticket


async def _advance(
    db: AsyncSession, ticket, actor, *statuses: str
) -> None:
    """Walk the ticket through a chain of legal status changes."""
    for s in statuses:
        await ticket_service.change_status(
            db, ticket.id, actor, StatusChangeRequest(to_status=s)  # type: ignore[arg-type]
        )


# --- US1: super_admin section -------------------------------------------------


async def test_dashboard_requires_auth(client) -> None:
    response = await client.get("/api/dashboard")
    assert response.status_code == 401


async def test_super_admin_status_counts(client, db, ticket_env) -> None:
    admin = ticket_env.admin
    await make_ticket(db, admin, ticket_env.category_open)  # open
    t = await make_ticket(db, admin, ticket_env.category_open)
    await _advance(db, t, admin, "in_progress")
    t = await make_ticket(db, admin, ticket_env.category_open)
    await _advance(db, t, admin, "in_progress", "on_hold")
    t = await make_ticket(db, admin, ticket_env.category_open)
    await _advance(db, t, admin, "in_progress", "done")
    await make_ticket(db, admin, ticket_env.category_approval)  # pending
    rejected = await make_ticket(db, admin, ticket_env.category_approval)
    await ticket_service.reject_ticket(
        db, rejected.id, ticket_env.leader, RejectRequest(reason="no")
    )
    await db.commit()

    await login_as(client, db, admin)
    response = await client.get("/api/dashboard")
    assert response.status_code == 200
    section = response.json()["super_admin"]
    assert section is not None
    assert section["status_counts"] == {
        "open": 1,
        "pending_approval": 1,
        "in_progress": 1,
        "on_hold": 1,
        "done": 1,
        "rejected": 1,
        "total": 6,
    }
    assert section["pending_approvals"] == 1


async def test_super_admin_team_stats(client, db, ticket_env) -> None:
    from tests.helpers import make_team, make_user

    empty_team = await make_team(db, name="Empty Team")
    await make_user(db, email="empty.member@example.com", team_id=empty_team.id)
    # Two tickets raised by Operations members, one by a Support member.
    await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    await make_ticket(db, ticket_env.member_a, ticket_env.category_open)
    await db.commit()

    await login_as(client, db, ticket_env.admin)
    response = await client.get("/api/dashboard")
    rows = {
        r["team"]["name"]: r["status_counts"]
        for r in response.json()["super_admin"]["team_stats"]
    }
    assert rows["Operations"]["total"] == 2
    assert rows["Operations"]["open"] == 2
    assert rows["Support"]["total"] == 1
    # A zero-ticket team appears with zeros — never omitted (spec US1-2).
    assert rows["Empty Team"]["total"] == 0
    assert rows["Empty Team"]["open"] == 0
    assert sum(r["total"] for r in rows.values()) == 3


async def test_super_admin_member_workload(client, db, ticket_env) -> None:
    admin = ticket_env.admin
    # member_a: one currently-assigned open ticket, zero completed.
    t_open = await make_ticket(db, admin, ticket_env.category_open)
    await ticket_service.assign_ticket(db, t_open.id, ticket_env.member_a.id, admin)
    # member_b: one completed ticket (assigned, then walked to done).
    t_done = await make_ticket(db, admin, ticket_env.category_open)
    await ticket_service.assign_ticket(db, t_done.id, ticket_env.member_b.id, admin)
    await _advance(db, t_done, ticket_env.member_b, "in_progress", "done")
    await db.commit()

    await login_as(client, db, admin)
    response = await client.get("/api/dashboard")
    rows = {
        r["member"]["id"]: r
        for r in response.json()["super_admin"]["member_workload"]
    }
    assert set(rows) == {
        ticket_env.leader.id,  # active Support-team user (leader) → zero row
        ticket_env.member_a.id,
        ticket_env.member_b.id,
    }
    assert rows[ticket_env.leader.id]["assigned_open"] == 0
    a = rows[ticket_env.member_a.id]
    assert a["assigned_open"] == 1
    assert a["completed"] == 0
    assert a["avg_completion_hours"] is None  # zero completed → null
    b = rows[ticket_env.member_b.id]
    assert b["assigned_open"] == 0
    assert b["completed"] == 1
    # Elapsed from the assignment event to the done event (same-second in
    # tests) — a small non-negative number of hours, never None.
    assert b["avg_completion_hours"] is not None
    assert 0 <= b["avg_completion_hours"] < 1


async def test_super_admin_empty_org_renders_zeros(client, db) -> None:
    from tests.conftest import login_as as _login
    from tests.helpers import make_team, make_user

    team = await make_team(db, name="Only Team")
    admin = await make_user(db, email="lone.admin@example.com", role="super_admin")
    member = await make_user(db, email="lone.member@example.com", team_id=team.id)
    await db.commit()

    client_none = None  # keep lint quiet; login below scopes the client
    assert client_none is None
    await _login(client, db, admin)
    response = await client.get("/api/dashboard")
    assert response.status_code == 200
    section = response.json()["super_admin"]
    assert section["status_counts"] == {
        "open": 0,
        "pending_approval": 0,
        "in_progress": 0,
        "on_hold": 0,
        "done": 0,
        "rejected": 0,
        "total": 0,
    }
    assert section["pending_approvals"] == 0
    stats = {r["team"]["name"]: r["status_counts"] for r in section["team_stats"]}
    assert stats["Only Team"]["total"] == 0
    # Workload rows exist for active Support-team members only — a
    # non-Support team's member never appears.
    assert section["member_workload"] == []


async def test_super_admin_section_null_for_other_roles(
    client, db, ticket_env
) -> None:
    await make_ticket(db, ticket_env.admin, ticket_env.category_open)
    await db.commit()

    await login_as(client, db, ticket_env.member_a)
    response = await client.get("/api/dashboard")
    assert response.status_code == 200
    assert response.json()["super_admin"] is None

    await login_as(client, db, ticket_env.other_leader)
    response = await client.get("/api/dashboard")
    assert response.json()["super_admin"] is None


# --- US2: team_leader section --------------------------------------------------

async def test_leader_section_scoped_to_led_team(client, db, ticket_env) -> None:
    """Team overview/raised_count/pending queue count only the leader's
    teams' tickets; a pending ticket from another team never appears."""
    # Two pending tickets from the leader's own team (requester), one from
    # a Support member (another team).
    await make_ticket(db, ticket_env.requester, ticket_env.category_approval)
    await make_ticket(db, ticket_env.requester, ticket_env.category_approval)
    await make_ticket(db, ticket_env.member_a, ticket_env.category_approval)
    # Assorted statuses raised by the leader's team for the overview.
    t_open = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    await _advance(db, t_open, ticket_env.admin, "in_progress")
    await db.commit()

    await login_as(client, db, ticket_env.other_leader)
    response = await client.get("/api/dashboard")
    assert response.status_code == 200
    section = response.json()["team_leader"]
    assert section is not None
    assert section["team_status_overview"] == {
        "open": 1,
        "pending_approval": 2,
        "in_progress": 1,
        "on_hold": 0,
        "done": 0,
        "rejected": 0,
        "total": 4,
    }
    assert section["raised_count"] == 4
    queue = section["pending_queue"]
    assert len(queue) == 2
    assert all(t["status"] == "pending_approval" for t in queue)
    assert {t["created_by"]["id"] for t in queue} == {ticket_env.requester.id}


async def test_leader_pending_queue_newest_first(client, db, ticket_env) -> None:
    first = await make_ticket(db, ticket_env.requester, ticket_env.category_approval)
    second = await make_ticket(db, ticket_env.requester, ticket_env.category_approval)
    await db.commit()

    await login_as(client, db, ticket_env.other_leader)
    response = await client.get("/api/dashboard")
    queue = response.json()["team_leader"]["pending_queue"]
    assert [t["id"] for t in queue] == [second.id, first.id]


async def test_leader_decision_history(client, db, ticket_env) -> None:
    # Per 003, only the designated approver (the Support Team Leader) decides
    # tickets — so the history shown is the Support leader's own decisions
    # on their team's tickets.
    approved = await make_ticket(
        db, ticket_env.member_a, ticket_env.category_approval
    )
    await ticket_service.approve_ticket(db, approved.id, ticket_env.leader)
    rejected = await make_ticket(
        db, ticket_env.member_b, ticket_env.category_approval
    )
    await ticket_service.reject_ticket(
        db, rejected.id, ticket_env.leader, RejectRequest(reason="dup")
    )
    await db.commit()

    await login_as(client, db, ticket_env.leader)
    response = await client.get("/api/dashboard")
    history = response.json()["team_leader"]["decision_history"]
    assert [h["ticket_id"] for h in history] == [rejected.id, approved.id]
    assert history[0]["decision"] == "rejected"
    assert history[0]["reason"] == "dup"
    assert history[0]["decided_at"] is not None
    assert history[1]["decision"] == "approved"
    assert history[1]["reason"] is None


async def test_leader_empty_queue_and_history(client, db, ticket_env) -> None:
    await login_as(client, db, ticket_env.other_leader)
    response = await client.get("/api/dashboard")
    assert response.status_code == 200
    section = response.json()["team_leader"]
    assert section["pending_queue"] == []
    assert section["decision_history"] == []


async def test_leader_section_null_for_other_roles(
    client, db, ticket_env
) -> None:
    await make_ticket(db, ticket_env.admin, ticket_env.category_open)
    await db.commit()
    for user in (ticket_env.admin, ticket_env.member_a):
        await login_as(client, db, user)
        response = await client.get("/api/dashboard")
        assert response.json()["team_leader"] is None, user.email


# --- US3: support_member section -----------------------------------------------


async def test_support_member_assigned_by_status(client, db, ticket_env) -> None:
    admin = ticket_env.admin
    t1 = await make_ticket(db, admin, ticket_env.category_open)  # open (new)
    t2 = await make_ticket(db, admin, ticket_env.category_open)
    t3 = await make_ticket(db, admin, ticket_env.category_open)
    t4 = await make_ticket(db, admin, ticket_env.category_open)
    for t in (t1, t2, t3, t4):
        await ticket_service.assign_ticket(db, t.id, ticket_env.member_a.id, admin)
    await _advance(db, t2, ticket_env.member_a, "in_progress")
    await _advance(db, t3, ticket_env.member_a, "in_progress", "on_hold")
    await _advance(db, t4, ticket_env.member_a, "in_progress", "done")
    # Teammate-assigned ticket must not count.
    t5 = await make_ticket(db, admin, ticket_env.category_open)
    await ticket_service.assign_ticket(db, t5.id, ticket_env.member_b.id, admin)
    await db.commit()

    await login_as(client, db, ticket_env.member_a)
    response = await client.get("/api/dashboard")
    assert response.status_code == 200
    section = response.json()["support_member"]
    assert section is not None
    assert section["assigned_by_status"] == {
        "open": 1,  # the "new/pending" group
        "pending_approval": 0,
        "in_progress": 1,
        "on_hold": 1,
        "done": 1,
        "rejected": 0,
        "total": 4,
    }


async def test_support_member_assigned_by_priority(client, db, ticket_env) -> None:
    admin = ticket_env.admin
    low = await make_ticket(db, admin, ticket_env.category_open, priority="low")
    high = await make_ticket(db, admin, ticket_env.category_open, priority="high")
    crit = await make_ticket(
        db, admin, ticket_env.category_open, priority="critical"
    )
    done_low = await make_ticket(
        db, admin, ticket_env.category_open, priority="low"
    )
    for t in (low, high, crit, done_low):
        await ticket_service.assign_ticket(db, t.id, ticket_env.member_b.id, admin)
    await _advance(db, done_low, ticket_env.member_b, "in_progress", "done")
    await db.commit()

    await login_as(client, db, ticket_env.member_b)
    response = await client.get("/api/dashboard")
    breakdown = response.json()["support_member"]["assigned_by_priority"]
    # Workable assigned tickets only (done excluded); absent priority → 0.
    assert breakdown == {"low": 1, "medium": 0, "high": 1, "critical": 1}


async def test_support_member_zero_assignments_empty_states(
    client, db, ticket_env
) -> None:
    await login_as(client, db, ticket_env.member_a)
    response = await client.get("/api/dashboard")
    section = response.json()["support_member"]
    assert section is not None
    assert section["assigned_by_status"]["total"] == 0
    assert section["assigned_by_priority"] == {
        "low": 0,
        "medium": 0,
        "high": 0,
        "critical": 0,
    }


async def test_support_member_presence_matrix(client, db, ticket_env) -> None:
    """support_member present only when the caller's own team is Support —
    alongside the base role section, never instead of it."""
    # Non-Support team member → null.
    await login_as(client, db, ticket_env.requester)
    response = await client.get("/api/dashboard")
    assert response.json()["support_member"] is None
    # Non-Support leader → null.
    await login_as(client, db, ticket_env.other_leader)
    response = await client.get("/api/dashboard")
    assert response.json()["support_member"] is None

    # Support member (team_member role) → support_member present alongside
    # their base-role section (the base section itself is US4 scope).
    await login_as(client, db, ticket_env.member_a)
    payload = (await client.get("/api/dashboard")).json()
    assert payload["support_member"] is not None
    assert payload["team_leader"] is None

    # Support Team Leader → support_member alongside their leader section.
    await login_as(client, db, ticket_env.leader)
    payload = (await client.get("/api/dashboard")).json()
    assert payload["support_member"] is not None
    assert payload["team_leader"] is not None
    assert payload["team_member"] is None


# --- US4: team_member section ---------------------------------------------------

async def test_team_member_my_tickets_and_counts(
    client, db, ticket_env
) -> None:
    """Raised tickets exactly the caller's, with status counts and the
    awaiting-response count (raised + OPEN + unassigned)."""
    t1 = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    t2 = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    t3 = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    t4 = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    t5 = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    # t4, t5 → in progress (not awaiting); t1–t3 stay OPEN/unassigned.
    for t in (t4, t5):
        await ticket_service.assign_ticket(db, t.id, ticket_env.member_a.id, ticket_env.admin)
    await _advance(db, t4, ticket_env.member_a, "in_progress")
    await _advance(db, t5, ticket_env.member_a, "in_progress")
    # Another member's ticket must not appear.
    await make_ticket(db, ticket_env.member_b, ticket_env.category_open)
    await db.commit()

    await login_as(client, db, ticket_env.requester)
    response = await client.get("/api/dashboard")
    assert response.status_code == 200
    section = response.json()["team_member"]
    assert section is not None
    my_ids = [t["id"] for t in section["my_tickets"]]
    assert set(my_ids) == {t1.id, t2.id, t3.id, t4.id, t5.id}
    assert len(my_ids) == 5
    assert section["status_counts"]["total"] == 5
    assert section["status_counts"]["in_progress"] == 2
    assert section["awaiting_response_count"] == 3


async def test_team_member_recent_activity(client, db, ticket_env) -> None:
    """Events on the caller's raised tickets, newest first, with ticket,
    event, actor, from/to status, timestamp — and never others' events."""
    mine = await make_ticket(
        db, ticket_env.requester, ticket_env.category_open,
        description="mine",
    )
    await ticket_service.assign_ticket(
        db, mine.id, ticket_env.member_a.id, ticket_env.admin
    )
    await _advance(db, mine, ticket_env.member_a, "in_progress")
    others = await make_ticket(
        db, ticket_env.member_a, ticket_env.category_open,
        description="others",
    )
    await ticket_service.assign_ticket(
        db, others.id, ticket_env.member_b.id, ticket_env.admin
    )
    await db.commit()

    await login_as(client, db, ticket_env.requester)
    response = await client.get("/api/dashboard")
    feed = response.json()["team_member"]["recent_activity"]
    assert len(feed) == 3  # created, assigned, status_changed — mine only
    event_types = [e["event_type"] for e in feed]
    assert event_types == ["status_changed", "assigned", "created"]
    assert all(e["ticket_id"] == mine.id for e in feed)
    first = feed[0]
    assert first["actor"]["id"] == ticket_env.member_a.id
    assert first["from_status"] == "open"
    assert first["to_status"] == "in_progress"
    assert first["created_at"] is not None
    # The AI detail payload is NEVER included in the feed (003 FR-016/017).
    assert all("detail" not in e for e in feed)


async def test_team_member_activity_capped_at_20(
    client, db, ticket_env
) -> None:
    """The feed never grows past 20 entries."""
    tickets = [
        await make_ticket(db, ticket_env.requester, ticket_env.category_open)
        for _ in range(3)
    ]
    for t in tickets:
        await ticket_service.assign_ticket(
            db, t.id, ticket_env.member_a.id, ticket_env.admin
        )
        await _advance(db, t, ticket_env.member_a, "in_progress")
    # 3 tickets × (created + assigned + status_changed) = 9 events; add churn
    # via on-hold/in-progress cycles — two rounds × 3 tickets × 2 = 12, so 21
    # total events exist and the feed must cap at 20.
    for _ in range(2):
        for t in tickets:
            await _advance(db, t, ticket_env.member_a, "on_hold", "in_progress")
    await db.commit()

    await login_as(client, db, ticket_env.requester)
    response = await client.get("/api/dashboard")
    feed = response.json()["team_member"]["recent_activity"]
    assert len(feed) == 20


async def test_team_member_section_null_for_other_roles(
    client, db, ticket_env
) -> None:
    await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    await db.commit()
    for user in (ticket_env.admin, ticket_env.other_leader):
        await login_as(client, db, user)
        response = await client.get("/api/dashboard")
        assert response.json()["team_member"] is None, user.email
