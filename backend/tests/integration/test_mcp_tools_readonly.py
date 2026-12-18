"""Read-only proof (feature 017, SC-003): the three read tools never
mutate anything.

Row counts across `tickets`, `ticket_comments`, `ticket_history` and
`notifications` are snapshotted before and after invoking `get_ticket`,
`search_tickets`, and `team_workload` on seeded data — zero deltas.
"""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notification import Notification
from app.models.ticket import Ticket
from app.models.ticket_comment import TicketComment
from app.models.ticket_history import TicketHistory
from mcp_server.identity import IdentityGuard
from tests.conftest import make_ticket

_COUNTED_TABLES = (Ticket, TicketComment, TicketHistory, Notification)


async def _snapshot(db: AsyncSession) -> dict[str, int]:
    return {
        model.__tablename__: (
            await db.execute(select(func.count()).select_from(model))
        ).scalar_one()
        for model in _COUNTED_TABLES
    }


async def test_read_tools_leave_zero_deltas(
    db: AsyncSession, ticket_env
) -> None:
    from app.services import ticket_service
    from mcp_server import tools

    env = ticket_env
    ticket = await make_ticket(db, env.member_a, env.category_open)
    await ticket_service.assign_ticket(db, ticket.id, env.member_b.id, env.leader)

    leader_view = IdentityGuard(user=env.leader)
    member_view = IdentityGuard(user=env.member_a)

    before = await _snapshot(db)

    assert (await tools.get_ticket(db, member_view, ticket.id)).status == "ok"
    assert (await tools.get_ticket(db, member_view, 999999)).status == "not_found"
    assert (
        await tools.search_tickets(db, member_view, query="broken")
    ).status == "ok"
    assert (await tools.search_tickets(db, member_view)).status == "ok"
    assert (await tools.team_workload(db, leader_view)).status == "ok"
    # A denied call is also side-effect free.
    assert (await tools.team_workload(db, member_view)).status == "denied"

    after = await _snapshot(db)
    assert after == before
