"""FastMCP instance and tool registration (thin — no tool bodies here).

Each registration is a thin adapter: identity guard + session from the
module state, then a call into the tested body in `tools.py`.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastmcp import FastMCP
from sqlalchemy.ext.asyncio import AsyncSession

from mcp_server.identity import IdentityGuard, get_identity_guard
from mcp_server.schemas import (
    CreateTicketResult,
    GetTicketResult,
    SearchTicketsResult,
    TeamWorkloadResult,
)
from app.core.database import get_session_factory

mcp = FastMCP("ticket-tools")


@asynccontextmanager
async def _tool_context() -> AsyncIterator[tuple[AsyncSession, IdentityGuard]]:
    """Per-call session + resolved identity (resolved once, cached)."""
    factory = get_session_factory()
    async with factory() as session:
        guard = await get_identity_guard()
        yield session, guard


def register_tools() -> None:
    @mcp.tool
    async def get_ticket(ticket_id: int) -> GetTicketResult:
        """Look up one ticket in full: current status, priority, creator and
        assignee names, the complete comment thread, history entries, and
        whether it is awaiting a response. Ticket ids outside your visibility
        are indistinguishable from nonexistent ones (both return not_found)."""
        async with _tool_context() as (db, guard):
            from mcp_server import tools

            return await tools.get_ticket(db, guard, ticket_id)

    @mcp.tool
    async def search_tickets(
        query: str | None = None,
        status: str | None = None,
        priority: str | None = None,
        limit: int = 20,
    ) -> SearchTicketsResult:
        """Search tickets the signed-in identity may view. Free-text query
        matches description text or an exact ticket id; optional status and
        priority filters; results capped at `limit` (default 20, max 50) with
        `truncated: true` and `total_visible_matches` when more exist.
        Visibility scoping always applies — results never exceed what the
        app would show this user. Invalid status/priority values return a
        structured invalid_input error, never a silent ignore."""
        async with _tool_context() as (db, guard):
            from mcp_server import tools

            return await tools.search_tickets(
                db, guard, query=query, status=status, priority=priority, limit=limit
            )

    @mcp.tool
    async def create_ticket(
        description: str, category: str, priority: str
    ) -> CreateTicketResult:
        """Create a ticket exactly as the web UI would, as the configured
        identity. HUMAN GATE: this executes only when the user approves the
        tool call in their MCP client — the server keeps no pending state.
        Category is matched by NAME (case/whitespace-insensitive, must be
        active); priority is one of low/medium/high/critical. Creation goes
        through the same service as a UI submission, so history and audit
        are identical, and a rejected or failed call writes nothing."""
        async with _tool_context() as (db, guard):
            from mcp_server import tools

            return await tools.create_ticket(
                db, guard, description=description, category=category,
                priority=priority,
            )

    @mcp.tool
    async def team_workload() -> TeamWorkloadResult:
        """Team Leader / Super Admin ONLY — anyone else is denied. One call:
        open tickets grouped per assignee across open/in_progress/on_hold,
        plus stale actionable tickets judged by the app's escalation
        staleness thresholds (critical 2 / high 5 / medium 10 / low 14 days
        since last activity). Deterministic — no AI involved, so it works
        even without an OPENAI_API_KEY."""
        async with _tool_context() as (db, guard):
            from mcp_server import tools

            return await tools.team_workload(db, guard)
