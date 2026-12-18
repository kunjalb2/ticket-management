"""US3 integration tests: the `team_workload` MCP tool (feature 017).

Per-assignee grouping over actionable tickets, staleness matching the
existing escalation thresholds (critical 2 / high 5 / medium 10 / low 14
days), terminal/pending_approval never shown, member ⇒ denied.
"""

from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ticket import Ticket
from app.models.ticket_history import TicketHistory
from app.schemas.ticket import StatusChangeRequest
from mcp_server.identity import IdentityGuard
from tests.conftest import make_ticket


async def _backdate_ticket(db: AsyncSession, ticket: Ticket, days: int) -> None:
    """Age a ticket AND its `created` history row by `days` so the derived
    last_activity_at sits beyond the staleness threshold."""
    stamp = datetime.now() - timedelta(days=days)
    ticket.created_at = stamp
    rows = (
        (
            await db.execute(
                select(TicketHistory).where(TicketHistory.ticket_id == ticket.id)
            )
        )
        .scalars()
        .all()
    )
    for row in rows:
        row.created_at = stamp
    await db.flush()


class TestLeaderWorkload:
    async def test_per_assignee_grouping_over_actionable_only(
        self, db: AsyncSession, ticket_env
    ) -> None:
        from app.services import ticket_service
        from mcp_server import tools

        env = ticket_env
        open_a1 = await make_ticket(db, env.member_a, env.category_open)
        open_a2 = await make_ticket(db, env.member_a, env.category_open)
        in_prog_b = await make_ticket(db, env.member_a, env.category_open)
        await ticket_service.assign_ticket(db, open_a1.id, env.member_a.id, env.leader)
        await ticket_service.assign_ticket(db, open_a2.id, env.member_a.id, env.leader)
        await ticket_service.assign_ticket(db, in_prog_b.id, env.member_b.id, env.leader)
        await ticket_service.change_status(
            db, in_prog_b.id, env.member_b,
            StatusChangeRequest(to_status="in_progress"),
        )

        result = await tools.team_workload(db, IdentityGuard(user=env.leader))
        assert result.status == "ok"
        by_name = {row.display_name: row for row in result.per_assignee}
        assert by_name[env.member_a.full_name].counts == {"open": 2}
        assert by_name[env.member_a.full_name].total == 2
        assert by_name[env.member_b.full_name].counts == {"in_progress": 1}
        assert by_name[env.member_b.full_name].total == 1

    async def test_stale_ticket_beyond_threshold_appears_with_stale_days(
        self, db: AsyncSession, ticket_env
    ) -> None:
        from app.services import ticket_service
        from mcp_server import tools

        env = ticket_env
        stale_low = await make_ticket(
            db, env.member_a, env.category_open, priority="low"
        )
        await ticket_service.assign_ticket(db, stale_low.id, env.member_a.id, env.leader)
        await _backdate_ticket(db, stale_low, days=30)  # low threshold: 14

        fresh = await make_ticket(db, env.member_a, env.category_open)
        await ticket_service.assign_ticket(db, fresh.id, env.member_a.id, env.leader)

        result = await tools.team_workload(db, IdentityGuard(user=env.leader))
        assert result.status == "ok"
        stale_ids = [item.id for item in result.stale]
        assert stale_low.id in stale_ids
        assert fresh.id not in stale_ids
        item = next(i for i in result.stale if i.id == stale_low.id)
        assert item.priority == "low"
        assert item.assignee == env.member_a.full_name
        expected_days = (datetime.now() - (datetime.now() - timedelta(days=30))).days
        assert abs(item.stale_days - expected_days) <= 1
        assert item.last_activity_at is not None

    async def test_terminal_and_pending_never_appear(
        self, db: AsyncSession, ticket_env
    ) -> None:
        env = ticket_env
        statuses = ("pending_approval", "done", "rejected")
        for status in statuses:
            db.add(
                Ticket(
                    category_id=env.category_open.id,
                    description=f"{status} ticket, invisible to workload",
                    priority="critical",
                    status=status,
                    created_by=env.member_a.id,
                    assigned_to=env.member_a.id,
                )
            )
        await db.flush()

        from mcp_server import tools

        result = await tools.team_workload(db, IdentityGuard(user=env.leader))
        assert result.status == "ok"
        # Grouping comes only from open/in_progress/on_hold — the three raw
        # rows must not contribute a single count, and stale is empty too.
        assert result.per_assignee == []
        assert result.stale == []


class TestRoleGate:
    async def test_member_identity_is_denied(
        self, db: AsyncSession, ticket_env
    ) -> None:
        from mcp_server import tools

        env = ticket_env
        result = await tools.team_workload(db, IdentityGuard(user=env.member_a))
        assert result.status == "denied"
        assert result.error_detail is not None
        assert result.per_assignee == []
        assert result.stale == []


class TestEmptyTeam:
    async def test_team_without_tickets_is_ok_and_empty(
        self, db: AsyncSession, ticket_env
    ) -> None:
        from mcp_server import tools

        env = ticket_env
        result = await tools.team_workload(db, IdentityGuard(user=env.other_leader))
        assert result.status == "ok"
        assert result.per_assignee == []
        assert result.stale == []
