"""MCP-style tool registry for the Ticket Assistant (feature 013, research D1/D2).

Tools follow the MCP tool-calling convention: a declarative JSON-Schema
definition for the wire format plus server-side execution as the signed-in
user. There are only READ tools (grounding) and DRAFT tools (propose a
pending action) — no tool reachable by the model ever writes a ticket or
comment; confirmed mutations are executed deterministically by
`assistant_service` (research D2, FR-013a/FR-014).

Results are JSON markers with stable shape, not prose — the model grounds
on data and cannot paraphrase it into invented facts (FR-010). Every tool
delegates to the existing services with the signed-in user as the viewer,
so visibility is identical to the UI by construction (FR-001/FR-002,
research D9).
"""

import json
from typing import Any

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.assistant import (
    AssistantActionKind,
    AssistantActionStatus,
    AssistantPendingAction,
)
from app.models.ticket import TicketStatus
from app.models.user import User
from app.schemas.assistant import CommentDraftPayload, TicketDraftPayload
from app.services import (
    category_service,
    comment_service,
    notification_service,
    ticket_service,
)

SEARCH_RESULT_LIMIT = 20

# Wire-format tool definitions sent to the model (research D1).
TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "search_tickets",
            "description": (
                "Search the tickets the user can see. `mine` restricts to "
                "tickets the user raised or is assigned to; `status` filters "
                "by status; `awaiting_approval` finds tickets pending "
                "approval; `query` matches words in the description."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "status": {"type": "string"},
                    "mine": {"type": "boolean"},
                    "awaiting_approval": {"type": "boolean"},
                    "limit": {"type": "integer"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_my_notifications",
            "description": (
                "Read the user's own notifications: unread count plus "
                "summaries. Read-only — this can never mark anything read."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "unread_only": {"type": "boolean"},
                    "limit": {"type": "integer"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "propose_ticket",
            "description": (
                "DRAFT a new ticket for the user to confirm. Derive ALL "
                "fields yourself from the request and the conversation — "
                "NEVER ask the user for the category or priority: match the "
                "request to the closest active category (call list_categories "
                "first when the context has no category yet), and choose the "
                "priority from the urgency in the request (work-blocking or "
                "locked-out-of-a-production/client system = critical; "
                "degraded-but-working or deadline pressure = high; routine = "
                "low/medium; an explicitly stated priority is used verbatim). "
                "Compose the description yourself: a concise problem "
                "statement followed by the user's own words and any inferred "
                "context. Call this tool with the complete draft in the SAME "
                "turn — ask a question ONLY when no plausible active category "
                "exists. Drafting creates nothing — the user must explicitly "
                "confirm."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "description": {"type": "string"},
                    "category_id": {"type": "integer"},
                    "priority": {
                        "type": "string",
                        "enum": ["low", "medium", "high", "critical"],
                    },
                },
                "required": ["description", "category_id", "priority"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "propose_comment",
            "description": (
                "DRAFT a comment on a ticket the user can see, for them to "
                "confirm. Resolve the target ticket yourself: use the ticket "
                "named in the request, or the one currently discussed in the "
                "conversation — if the reference matches exactly one visible "
                "ticket, proceed with it WITHOUT asking. Only when the "
                "reference genuinely matches several visible tickets, ask "
                "exactly ONE question listing the candidates. Infer the body "
                "from the user's words, and set is_question=true only when "
                "the user is asking the ticket's respondent a question. "
                "Drafting posts nothing — the user must explicitly confirm."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "ticket_id": {"type": "integer"},
                    "body": {"type": "string"},
                    "is_question": {"type": "boolean"},
                },
                "required": ["ticket_id", "body"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_categories",
            "description": (
                "List the active ticket categories (id and name) so you can "
                "match the user's request to the closest existing category "
                "yourself. Call this whenever a draft needs a category and "
                "the context does not already contain one."
            ),
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_ticket",
            "description": (
                "Fetch one ticket's grounded details: status, priority, "
                "description, assignee, category, and recent activity. "
                "Returns found=false when the ticket does not exist or the "
                "user may not see it."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "ticket_id": {"type": "integer", "description": "Ticket id"}
                },
                "required": ["ticket_id"],
            },
        },
    },
]


def _not_found() -> str:
    return json.dumps({"found": False, "reason": "not_found"})


def _not_visible() -> str:
    # No ticket fields whatsoever (FR-002 — parity with the UI's 403).
    return json.dumps({"found": False, "reason": "not_visible"})


async def _get_ticket(db: AsyncSession, user: User, args_json: str) -> str:
    args = json.loads(args_json)
    ticket_id = int(args["ticket_id"])
    try:
        ticket = await ticket_service.get_ticket(db, user, ticket_id)
    except HTTPException as exc:
        if exc.status_code == 404:
            return _not_found()
        return _not_visible()

    history = await ticket_service.get_history(db, user, ticket.id)
    comments = await comment_service.list_comments(db, user, ticket.id)
    awaiting = await comment_service.ticket_is_awaiting_response(db, ticket)

    recent = [
        {
            "event": h.event_type.value,
            "to_status": h.to_status.value if h.to_status else None,
        }
        for h in history[-5:]
    ]
    recent_comments = [
        {"author": c.author.full_name, "body": c.body, "is_question": c.is_question}
        for c in comments[-5:]
    ]
    return json.dumps(
        {
            "found": True,
            "id": ticket.id,
            "status": ticket.status.value,
            "priority": ticket.priority.value,
            "description": ticket.description,
            "category": ticket.category.name,
            "assignee": ticket.assignee.full_name if ticket.assignee else None,
            "awaiting_response": awaiting,
            "recent_activity": recent,
            "recent_comments": recent_comments,
        }
    )


async def _search_tickets(db: AsyncSession, user: User, args_json: str) -> str:
    args = json.loads(args_json)
    status_filter: TicketStatus | None = None
    if args.get("awaiting_approval"):
        status_filter = TicketStatus.pending_approval
    elif args.get("status"):
        try:
            status_filter = TicketStatus(args["status"])
        except ValueError:
            return json.dumps({"tickets": [], "error": "unknown_status"})

    mine = bool(args.get("mine"))
    tickets = await ticket_service.list_tickets(
        db,
        user,
        ticket_status=status_filter,
        q=args.get("query") or None,
    )
    if mine:
        # "Mine" is created-OR-assigned, which list_tickets cannot express
        # (it AND-composes those params) — post-filter the already-scoped
        # list instead; a narrower filter can never widen visibility.
        tickets = [
            t
            for t in tickets
            if t.created_by == user.id or t.assigned_to == user.id
        ]
    limit = min(int(args.get("limit") or SEARCH_RESULT_LIMIT), SEARCH_RESULT_LIMIT)
    return json.dumps(
        {
            "tickets": [
                {
                    "id": t.id,
                    "status": t.status.value,
                    "priority": t.priority.value,
                    "description": t.description[:200],
                    "category": t.category.name,
                    "assignee": t.assignee.full_name if t.assignee else None,
                }
                for t in tickets[:limit]
            ]
        }
    )


async def _get_my_notifications(db: AsyncSession, user: User, args_json: str) -> str:
    args = json.loads(args_json)
    items, unread = await notification_service.list_for_user(db, user)
    if args.get("unread_only"):
        items = [n for n in items if not n.is_read]
    limit = min(int(args.get("limit") or SEARCH_RESULT_LIMIT), SEARCH_RESULT_LIMIT)
    # Read-only by design: no mark-read tool exists (spec assumption).
    return json.dumps(
        {
            "unread_count": unread,
            "notifications": [
                {
                    "id": n.id,
                    "type": n.type.value,
                    "message": n.message,
                    "ticket_id": n.ticket_id,
                    "is_read": n.is_read,
                }
                for n in items[:limit]
            ],
        }
    )


async def _create_pending_action(
    db: AsyncSession,
    user: User,
    kind: AssistantActionKind,
    payload: dict[str, Any],
) -> AssistantPendingAction:
    """Supersede any live draft — at most one pending action per user
    (research D3/D6) — then store the new one. DRAFT ONLY: this never
    touches tickets or comments (research D2)."""
    from sqlalchemy import delete

    await db.execute(
        delete(AssistantPendingAction).where(
            AssistantPendingAction.user_id == user.id,
            AssistantPendingAction.status == AssistantActionStatus.pending,
        )
    )
    action = AssistantPendingAction(
        user_id=user.id,
        kind=kind,
        payload=payload,
        status=AssistantActionStatus.pending,
    )
    db.add(action)
    await db.flush()
    return action


async def _propose_ticket(db: AsyncSession, user: User, args_json: str) -> str:
    data = TicketDraftPayload.model_validate(json.loads(args_json))
    action = await _create_pending_action(
        db,
        user,
        AssistantActionKind.create_ticket,
        data.model_dump(mode="json"),
    )
    return json.dumps(
        {
            "draft_created": True,
            "kind": "create_ticket",
            "draft": action.payload,
            "instruction": (
                "Present this exact content to the user and ask them to "
                "confirm. Do NOT create anything — creation happens only "
                "after the user's explicit confirmation."
            ),
        }
    )


async def _propose_comment(db: AsyncSession, user: User, args_json: str) -> str:
    data = CommentDraftPayload.model_validate(json.loads(args_json))
    # View access checked at DRAFT time (FR-002) — re-checked at execution
    # time by comment_service.post_comment (defense in depth).
    try:
        await ticket_service.get_ticket(db, user, data.ticket_id)
    except HTTPException as exc:
        if exc.status_code == 404:
            return json.dumps({"draft_created": False, "error": "ticket_not_found"})
        return json.dumps({"draft_created": False, "error": "ticket_not_visible"})

    action = await _create_pending_action(
        db,
        user,
        AssistantActionKind.add_comment,
        data.model_dump(mode="json"),
    )
    return json.dumps(
        {
            "draft_created": True,
            "kind": "add_comment",
            "draft": action.payload,
            "instruction": (
                "Present this exact comment to the user and ask them to "
                "confirm. Do NOT post anything — posting happens only after "
                "the user's explicit confirmation."
            ),
        }
    )


async def _list_categories(db: AsyncSession, args_json: str) -> str:
    # Active categories only (FR-003 — the assistant never proposes an
    # inactive or invented category); categories are global (feature 002).
    categories = await category_service.list_categories(db)
    return json.dumps(
        {"categories": [{"id": c.id, "name": c.name} for c in categories]}
    )


async def execute_tool(
    db: AsyncSession,
    user: User,
    name: str,
    arguments_json: str,
) -> str:
    """Dispatch one model-requested tool call; returns the tool result as a
    JSON string for the next model iteration (MCP convention)."""
    if name == "get_ticket":
        return await _get_ticket(db, user, arguments_json)
    if name == "list_categories":
        return await _list_categories(db, arguments_json)
    if name == "search_tickets":
        return await _search_tickets(db, user, arguments_json)
    if name == "get_my_notifications":
        return await _get_my_notifications(db, user, arguments_json)
    if name == "propose_ticket":
        return await _propose_ticket(db, user, arguments_json)
    if name == "propose_comment":
        return await _propose_comment(db, user, arguments_json)
    return json.dumps({"error": f"Unknown tool: {name}"})
