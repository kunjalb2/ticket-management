"""Tool bodies (feature 017): services in, typed schemas out.

Thin by design — visibility, validation, and business rules come verbatim
from `app/services/*`; this layer only composes them and maps
`HTTPException` to the structured outcome envelope (contracts/tools.md):
404 AND 403 → `not_found` (FR-002, no existence leak), validation errors →
`invalid_input`. Tools take an injected session + IdentityGuard so tests
drive them directly; server.py supplies the real ones at registration.
"""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from fastapi import HTTPException

from app.models.base import UserRole
from app.models.ticket import Ticket, TicketPriority, TicketStatus
from app.models.ticket_history import TicketHistory
from app.models.user import User
from app.schemas.ticket import TicketCreate
from app.services import (
    category_service,
    comment_service,
    escalation_service,
    ticket_service,
)
from mcp_server.identity import IdentityGuard
from mcp_server.schemas import (
    AssigneeLoad,
    CommentItem,
    CreateTicketResult,
    GetTicketResult,
    HistoryItem,
    SearchResultItem,
    SearchTicketsResult,
    StaleTicketItem,
    TeamWorkloadResult,
    TicketSummary,
)

_NOT_FOUND_DETAIL = "Ticket not found or not visible to you"

# Conversational payload cap (research D5, contracts/tools.md): default 20,
# hard clamp at 50 — larger values are clamped, never rejected.
SEARCH_DEFAULT_LIMIT = 20
SEARCH_MAX_LIMIT = 50

_EXCERPT_CHARS = 200


async def _user_names(
    db: AsyncSession, user_ids: set[int | None]
) -> dict[int, str]:
    """Display names for a batch of user ids (never N+1); None ids
    (unassigned) are dropped here, not at every call site."""
    ids = {uid for uid in user_ids if uid is not None}
    if not ids:
        return {}
    result = await db.execute(select(User).where(User.id.in_(ids)))
    return {user.id: user.full_name for user in result.scalars().all()}


async def get_ticket(
    db: AsyncSession, guard: IdentityGuard, ticket_id: int
) -> GetTicketResult:
    """The full picture of one visible ticket: state, participants,
    comments, history, computed awaiting_response."""
    if guard.user is None:
        return GetTicketResult(
            status="unavailable", error_detail=guard.unavailable_reason
        )
    viewer = guard.user
    try:
        ticket = await ticket_service.get_ticket(db, viewer, ticket_id)
        comments = await comment_service.list_comments(db, viewer, ticket_id)
        history = await ticket_service.get_history(db, viewer, ticket_id)
    except HTTPException as exc:
        if exc.status_code in (403, 404):
            # FR-002: out-of-scope and missing are indistinguishable here.
            return GetTicketResult(status="not_found", error_detail=_NOT_FOUND_DETAIL)
        raise

    names = await _user_names(
        db, {ticket.created_by, ticket.assigned_to} | {row.actor_id for row in history}
    )
    return GetTicketResult(
        status="ok",
        ticket=TicketSummary(
            id=ticket.id,
            status=ticket.status,
            priority=ticket.priority,
            description=ticket.description,
            created_at=ticket.created_at,
            awaiting_response=comment_service.compute_awaiting_response(
                comments, ticket
            ),
            creator=names[ticket.created_by],
            assignee=(
                names.get(ticket.assigned_to) if ticket.assigned_to else None
            ),
        ),
        comments=[
            CommentItem(
                author=comment.author.full_name,
                content=comment.body,
                is_question=comment.is_question,
                created_at=comment.created_at,
            )
            for comment in comments
        ],
        history=[
            HistoryItem(
                event_type=str(getattr(row.event_type, "value", row.event_type)),
                actor=names.get(row.actor_id) if row.actor_id else None,
                from_status=row.from_status,
                to_status=row.to_status,
                created_at=row.created_at,
            )
            for row in history
        ],
    )


async def search_tickets(
    db: AsyncSession,
    guard: IdentityGuard,
    query: str | None = None,
    status: str | None = None,
    priority: str | None = None,
    limit: int = SEARCH_DEFAULT_LIMIT,
) -> SearchTicketsResult:
    """Scoped, filtered, capped search over tickets the identity may view.
    Enum params arrive as strings and are validated here so bad values yield
    the structured `invalid_input` outcome instead of a protocol error."""
    if guard.user is None:
        return SearchTicketsResult(
            status="unavailable", error_detail=guard.unavailable_reason
        )
    status_value: TicketStatus | None = None
    if status is not None:
        try:
            status_value = TicketStatus(status)
        except ValueError:
            return SearchTicketsResult(
                status="invalid_input",
                error_detail=(
                    f"status must be one of: "
                    f"{', '.join(s.value for s in TicketStatus)}"
                ),
            )
    priority_value: TicketPriority | None = None
    if priority is not None:
        try:
            priority_value = TicketPriority(priority)
        except ValueError:
            return SearchTicketsResult(
                status="invalid_input",
                error_detail=(
                    f"priority must be one of: "
                    f"{', '.join(p.value for p in TicketPriority)}"
                ),
            )

    effective_limit = max(1, min(limit, SEARCH_MAX_LIMIT))
    tickets = await ticket_service.list_tickets(
        db, guard.user, q=query, ticket_status=status_value, priority=priority_value
    )
    total = len(tickets)
    sliced = tickets[:effective_limit]
    names = await _user_names(
        db,
        {
            uid
            for ticket in sliced
            for uid in (ticket.created_by, ticket.assigned_to)
        },
    )
    return SearchTicketsResult(
        status="ok",
        results=[
            SearchResultItem(
                id=ticket.id,
                status=ticket.status,
                priority=ticket.priority,
                creator=names.get(ticket.created_by, ""),
                assignee=(
                    names.get(ticket.assigned_to) if ticket.assigned_to else None
                ),
                created_at=ticket.created_at,
                description_excerpt=ticket.description[:_EXCERPT_CHARS],
            )
            for ticket in sliced
        ],
        total_visible_matches=total,
        truncated=total > effective_limit,
    )


async def create_ticket(
    db: AsyncSession,
    guard: IdentityGuard,
    description: str,
    category: str,
    priority: str,
) -> CreateTicketResult:
    """The single write tool — UI-identical creation (SC-003 parity).
    Resolves the category NAME case/whitespace-insensitively, then routes
    through TicketCreate + ticket_service.create_ticket verbatim; the human
    gate is the client's tool-approval prompt, and no pending state is kept."""
    if guard.user is None:
        return CreateTicketResult(
            status="unavailable", error_detail=guard.unavailable_reason
        )
    try:
        priority_value = TicketPriority(priority)
    except ValueError:
        return CreateTicketResult(
            status="invalid_input",
            error_detail=(
                f"priority must be one of: "
                f"{', '.join(p.value for p in TicketPriority)}"
            ),
        )

    # Name resolution against ALL categories so unknown vs. inactive are
    # distinguishable problems — both map to invalid_input per the contract.
    categories = await category_service.list_categories(
        db, include_inactive=True
    )
    wanted = category.strip().casefold()
    match = next(
        (c for c in categories if c.name.strip().casefold() == wanted), None
    )
    if match is None:
        return CreateTicketResult(
            status="invalid_input",
            error_detail=f"Unknown category: {category!r}",
        )
    if not match.is_active:
        return CreateTicketResult(
            status="invalid_input",
            error_detail=f"Category is deactivated: {match.name!r}",
        )

    from pydantic import ValidationError

    try:
        data = TicketCreate(
            category_id=match.id, description=description, priority=priority_value
        )
    except ValidationError as exc:
        return CreateTicketResult(
            status="invalid_input", error_detail=exc.errors()[0]["msg"]
        )

    try:
        ticket = await ticket_service.create_ticket(db, data, guard.user)
    except HTTPException as exc:
        # 409 inactive category / any validation-path failure → invalid_input.
        return CreateTicketResult(status="invalid_input", error_detail=str(exc.detail))
    return CreateTicketResult(
        status="ok", ticket_id=ticket.id, initial_status=ticket.status
    )


async def team_workload(
    db: AsyncSession, guard: IdentityGuard
) -> TeamWorkloadResult:
    """Leader/admin team overview: per-assignee load over actionable tickets
    plus stale tickets via the existing escalation staleness rules — fully
    deterministic, never calls AI enrichment (works with an empty key)."""
    if guard.user is None:
        return TeamWorkloadResult(
            status="unavailable", error_detail=guard.unavailable_reason
        )
    viewer = guard.user
    if viewer.role not in (UserRole.team_leader, UserRole.super_admin):
        # Mirrors require_role(team_leader, super_admin) semantics (research D6).
        return TeamWorkloadResult(
            status="denied",
            error_detail="Only a Team Leader or Super Admin may view team workload",
        )

    actionable = await ticket_service.apply_scope(
        db,
        select(Ticket).where(Ticket.status.in_(escalation_service._ACTIONABLE_STATUSES)),
        viewer,
    )
    tickets = list((await db.execute(actionable)).scalars().all())

    history_rows: list[TicketHistory] = (
        list(
            (
                await db.execute(
                    select(TicketHistory).where(
                        TicketHistory.ticket_id.in_([t.id for t in tickets])
                    )
                )
            ).scalars().all()
        )
        if tickets
        else []
    )
    history_by_ticket: dict[int, list[TicketHistory]] = {}
    for row in history_rows:
        history_by_ticket.setdefault(row.ticket_id, []).append(row)

    names = await _user_names(
        db,
        {uid for t in tickets for uid in (t.created_by, t.assigned_to)},
    )
    now = datetime.now()

    grouped: dict[int, dict[TicketStatus, int]] = {}
    stale_items: list[StaleTicketItem] = []
    for ticket in tickets:
        if ticket.assigned_to is not None:
            counts = grouped.setdefault(ticket.assigned_to, {})
            counts[ticket.status] = counts.get(ticket.status, 0) + 1
        rows = history_by_ticket.get(ticket.id, [])
        last_activity = escalation_service.last_activity_at_from_history(
            rows, ticket
        )
        if escalation_service.is_stale(ticket.priority, last_activity, now):
            stale_items.append(
                StaleTicketItem(
                    id=ticket.id,
                    priority=ticket.priority,
                    status=ticket.status,
                    assignee=(
                        names.get(ticket.assigned_to)
                        if ticket.assigned_to
                        else None
                    ),
                    last_activity_at=last_activity,
                    stale_days=max(0, (now - last_activity).days),
                )
            )

    # Most severe first (smaller threshold = hotter), oldest activity first.
    stale_items.sort(
        key=lambda item: (
            escalation_service.STALENESS_THRESHOLD_DAYS[item.priority],
            item.last_activity_at,
            item.id,
        )
    )
    per_assignee = [
        AssigneeLoad(
            display_name=names[user_id],
            counts=counts,
            total=sum(counts.values()),
        )
        for user_id, counts in sorted(
            grouped.items(), key=lambda kv: names.get(kv[0], "")
        )
    ]
    return TeamWorkloadResult(status="ok", per_assignee=per_assignee, stale=stale_items)
