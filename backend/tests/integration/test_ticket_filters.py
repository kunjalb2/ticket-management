"""Shared ticket list: search, filters, sorting (feature 005, contracts/api.md).

Scoping is applied BEFORE any filter — no query value can widen visibility
(FR-008); every filter ANDs within the caller's scope.
"""

from datetime import datetime

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ticket import Ticket, TicketStatus
from tests.conftest import login_as, make_ticket


async def _seed_filter_env(db: AsyncSession, ticket_env):
    """Five tickets across descriptions, priorities, statuses, teams, dates.

    A: high, open,      Operations requester, 2026-01-10
    B: low,  open,      Support member_a → member_b, 2026-01-15
    C: critical, open,  Support member_b, 2026-01-20
    D: medium, pending, Operations requester → member_a, 2026-01-05
    E: high, in_progress, Operations requester, 2026-01-25
    """
    env = ticket_env

    async def _dated(ticket, created_at: datetime):
        ticket.created_at = created_at
        await db.commit()
        return ticket

    a = await _dated(
        await make_ticket(
            db, env.requester, env.category_open,
            description="Alpha printer broken", priority="high",
        ),
        datetime(2026, 1, 10, 12, 0, 0),
    )
    b = await make_ticket(
        db, env.member_a, env.category_open,
        description="beta vpn drops", priority="low",
    )
    b.created_at = datetime(2026, 1, 15, 9, 0, 0)
    b.assigned_to = env.member_b.id
    await db.commit()
    c = await _dated(
        await make_ticket(
            db, env.member_b, env.category_open,
            description="Gamma alpha restore", priority="critical",
        ),
        datetime(2026, 1, 20, 10, 0, 0),
    )
    d = await make_ticket(
        db, env.requester, env.category_approval,
        description="delta monitor flicker", priority="medium",
    )
    d.created_at = datetime(2026, 1, 5, 8, 0, 0)
    d.assigned_to = env.member_a.id
    await db.commit()
    e = await make_ticket(
        db, env.requester, env.category_open,
        description="epsilon keyboard", priority="high",
    )
    e.created_at = datetime(2026, 1, 25, 16, 0, 0)
    await db.commit()
    await db.execute(
        update(Ticket)
        .where(Ticket.id == e.id)
        .values(status=TicketStatus.in_progress)
    )
    await db.commit()
    return a, b, c, d, e


async def _ids(client, **params) -> set[int]:
    response = await client.get("/api/tickets", params=params)
    assert response.status_code == 200, response.text
    return {t["id"] for t in response.json()}


async def _ordered(client, **params) -> list[int]:
    response = await client.get("/api/tickets", params=params)
    assert response.status_code == 200, response.text
    return [t["id"] for t in response.json()]


async def test_search_matches_description_case_insensitive(
    client, db, ticket_env
) -> None:
    a, _, c, _, _ = await _seed_filter_env(db, ticket_env)
    await login_as(client, db, ticket_env.admin)
    ids = await _ids(client, q="alpha")
    assert ids == {a.id, c.id}
    ids = await _ids(client, q="ALPHA")  # case-insensitive
    assert ids == {a.id, c.id}


async def test_search_matches_ticket_id_exactly(
    client, db, ticket_env
) -> None:
    a, _, _, _, _ = await _seed_filter_env(db, ticket_env)
    await login_as(client, db, ticket_env.admin)
    assert await _ids(client, q=str(a.id)) == {a.id}


async def test_search_whitespace_only_ignored(client, db, ticket_env) -> None:
    await _seed_filter_env(db, ticket_env)
    await login_as(client, db, ticket_env.admin)
    all_ids = await _ids(client)
    assert len(all_ids) == 5
    assert await _ids(client, q="   ") == all_ids


async def test_filter_status_alone(client, db, ticket_env) -> None:
    _, _, _, d, _ = await _seed_filter_env(db, ticket_env)
    await login_as(client, db, ticket_env.admin)
    assert await _ids(client, status="pending_approval") == {d.id}


async def test_filter_priority_alone(client, db, ticket_env) -> None:
    _, _, c, _, _ = await _seed_filter_env(db, ticket_env)
    await login_as(client, db, ticket_env.admin)
    assert await _ids(client, priority="critical") == {c.id}


async def test_filter_category_alone(client, db, ticket_env) -> None:
    _, _, _, d, _ = await _seed_filter_env(db, ticket_env)
    await login_as(client, db, ticket_env.admin)
    assert await _ids(client, category_id=d.category_id) == {d.id}


async def test_filter_assigned_to_alone(client, db, ticket_env) -> None:
    a, b, c, d, e = await _seed_filter_env(db, ticket_env)
    await login_as(client, db, ticket_env.admin)
    assert await _ids(client, assigned_to=ticket_env.member_a.id) == {d.id}
    assert await _ids(client, assigned_to=ticket_env.member_b.id) == {b.id}


async def test_filter_created_by_alone(client, db, ticket_env) -> None:
    a, _, _, d, e = await _seed_filter_env(db, ticket_env)
    await login_as(client, db, ticket_env.admin)
    assert await _ids(client, created_by=ticket_env.requester.id) == {
        a.id, d.id, e.id,
    }


async def test_filter_team_by_creator_team(client, db, ticket_env) -> None:
    a, b, c, d, e = await _seed_filter_env(db, ticket_env)
    await login_as(client, db, ticket_env.admin)
    assert await _ids(client, team_id=ticket_env.support.id) == {b.id, c.id}
    assert await _ids(client, team_id=ticket_env.operations.id) == {
        a.id, d.id, e.id,
    }


async def test_date_range_inclusive_and_open_sides(
    client, db, ticket_env
) -> None:
    a, b, c, d, e = await _seed_filter_env(db, ticket_env)
    await login_as(client, db, ticket_env.admin)
    # Inclusive start of day: everything on/after Jan 10 (D is Jan 5).
    ids = await _ids(client, created_from="2026-01-10")
    assert ids == {a.id, b.id, c.id, e.id}
    # Inclusive end of day: everything on/before end of Jan 15 (D included).
    ids = await _ids(client, created_to="2026-01-15")
    assert ids == {a.id, b.id, d.id}
    # Open-ended sides compose.
    assert await _ids(client, created_from="2026-01-16", priority="critical") == {c.id}


async def test_created_from_after_created_to_422(
    client, db, ticket_env
) -> None:
    await _seed_filter_env(db, ticket_env)
    await login_as(client, db, ticket_env.admin)
    response = await client.get(
        "/api/tickets",
        params={"created_from": "2026-02-01", "created_to": "2026-01-01"},
    )
    assert response.status_code == 422


async def test_invalid_sort_and_order_422(client, db, ticket_env) -> None:
    await _seed_filter_env(db, ticket_env)
    await login_as(client, db, ticket_env.admin)
    assert (await client.get("/api/tickets", params={"sort": "bogus"})).status_code == 422
    assert (await client.get("/api/tickets", params={"order": "sideways"})).status_code == 422


async def test_priority_sort_severity_order_with_tiebreak(
    client, db, ticket_env
) -> None:
    """Severity order (critical > high > medium > low), never alphabetical;
    equal priorities tie-break created_at DESC, id DESC."""
    a, b, c, d, e = await _seed_filter_env(db, ticket_env)
    await login_as(client, db, ticket_env.admin)
    assert await _ordered(client, sort="priority") == [
        c.id,  # critical
        e.id, a.id,  # high — newer (Jan 25) before older (Jan 10)
        d.id,  # medium
        b.id,  # low
    ]
    # Ascending: reversed severity, tie-break created_at ASC, id DESC.
    assert await _ordered(client, sort="priority", order="asc") == [
        b.id, d.id, a.id, e.id, c.id,
    ]


async def test_sort_updated_at(client, db, ticket_env) -> None:
    a, b, _, _, _ = await _seed_filter_env(db, ticket_env)
    await db.execute(
        update(Ticket).where(Ticket.id == b.id).values(
            updated_at=datetime(2099, 1, 1, 0, 0, 0)
        )
    )
    await db.commit()
    await login_as(client, db, ticket_env.admin)
    ordered = await _ordered(client, sort="updated_at")
    assert ordered[0] == b.id
    assert a.id in ordered


async def test_combination_three_filters_and_priority_sort(
    client, db, ticket_env
) -> None:
    """SC-002: status + priority + date range together return exactly the
    scoped intersection, priority-ordered."""
    a, _, _, _, _ = await _seed_filter_env(db, ticket_env)
    await login_as(client, db, ticket_env.admin)
    assert await _ordered(
        client,
        status="open",
        priority="high",
        created_from="2026-01-09",
        sort="priority",
    ) == [a.id]


async def test_combination_only_narrows(client, db, ticket_env) -> None:
    """Category + assigned member + team together only narrow, never widen."""
    _, b, _, _, _ = await _seed_filter_env(db, ticket_env)
    await login_as(client, db, ticket_env.admin)
    assert await _ids(
        client,
        category_id=ticket_env.category_open.id,
        assigned_to=ticket_env.member_b.id,
        team_id=ticket_env.support.id,
    ) == {b.id}
    # Adding any further filter shrinks or empties — never grows.
    assert await _ids(
        client,
        category_id=ticket_env.category_open.id,
        assigned_to=ticket_env.member_b.id,
        team_id=ticket_env.support.id,
        priority="critical",
    ) == set()


async def test_scope_applied_before_filters_never_widens(
    client, db, ticket_env
) -> None:
    """Out-of-scope team/assignee filter values yield zero rows (FR-008)."""
    await _seed_filter_env(db, ticket_env)
    await login_as(client, db, ticket_env.requester)  # scope: own tickets only
    assert await _ids(client, team_id=ticket_env.support.id) == set()
    assert await _ids(client, assigned_to=ticket_env.member_b.id) == set()


async def test_no_match_returns_empty_not_error(client, db, ticket_env) -> None:
    await _seed_filter_env(db, ticket_env)
    await login_as(client, db, ticket_env.admin)
    assert await _ids(
        client, priority="critical", created_by=ticket_env.requester.id
    ) == set()


async def test_per_role_scope_on_list(client, db, ticket_env) -> None:
    a, b, c, d, e = await _seed_filter_env(db, ticket_env)
    all_ids = {a.id, b.id, c.id, d.id, e.id}

    await login_as(client, db, ticket_env.admin)
    assert await _ids(client) == all_ids

    await login_as(client, db, ticket_env.leader)  # Support leader: all
    assert await _ids(client) == all_ids

    await login_as(client, db, ticket_env.requester)  # member: own
    assert await _ids(client) == {a.id, d.id, e.id}

    await login_as(client, db, ticket_env.member_a)  # member: created ∪ assigned
    assert await _ids(client) == {b.id, d.id}

    # Regular leader: led-team raised ∪ own (feature 005 extension).
    await login_as(client, db, ticket_env.other_leader)
    assert await _ids(client) == {a.id, d.id, e.id}
