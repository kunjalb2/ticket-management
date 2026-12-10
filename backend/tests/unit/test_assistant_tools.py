"""Assistant tool registry unit tests (feature 013 — T011/T015/T018/T025).

Every tool must delegate to the existing services with the signed-in user
as the viewer (FR-001/FR-002, research D9) and return JSON markers the
model can ground on — never prose it could paraphrase into invented facts
(FR-010).
"""

import json

import pytest

from app.services import assistant_service, assistant_tools, ticket_service


def _enable(monkeypatch) -> None:
    from types import SimpleNamespace

    monkeypatch.setattr(
        assistant_service, "get_settings", lambda: SimpleNamespace(openai_api_key="sk-test")
    )
from tests.conftest import make_ticket


def parse(result: str) -> dict:
    return json.loads(result)


# --- T011: get_ticket ----------------------------------------------------------------


async def test_get_ticket_returns_details_for_visible_ticket(db, ticket_env) -> None:
    ticket = await make_ticket(db, ticket_env.requester, ticket_env.category_open)

    raw = await assistant_tools.execute_tool(
        db, ticket_env.requester, "get_ticket", json.dumps({"ticket_id": ticket.id})
    )
    data = parse(raw)

    assert data["found"] is True
    assert data["id"] == ticket.id
    assert data["status"] == "open"
    assert data["priority"] == "medium"
    assert data["description"]


async def test_get_ticket_denied_marker_for_invisible_ticket(db, ticket_env) -> None:
    ticket = await make_ticket(db, ticket_env.requester, ticket_env.category_open)

    # member_a is in Support; the requester is in Operations — no visibility.
    raw = await assistant_tools.execute_tool(
        db, ticket_env.member_a, "get_ticket", json.dumps({"ticket_id": ticket.id})
    )
    data = parse(raw)

    assert data["found"] is False
    assert data["reason"] == "not_visible"
    # No ticket details may leak (FR-002).
    assert "title" not in data and "status" not in data


async def test_get_ticket_not_found_marker_for_missing_ticket(db, ticket_env) -> None:
    raw = await assistant_tools.execute_tool(
        db, ticket_env.requester, "get_ticket", json.dumps({"ticket_id": 999999})
    )
    data = parse(raw)

    assert data["found"] is False
    assert data["reason"] == "not_found"


async def test_tool_definitions_declare_get_ticket() -> None:
    names = {d["function"]["name"] for d in assistant_tools.TOOL_DEFINITIONS}
    assert "get_ticket" in names


# --- T015: search_tickets ------------------------------------------------------------


async def test_search_mine_returns_only_callers_tickets(db, ticket_env) -> None:
    own = await make_ticket(db, ticket_env.member_a, ticket_env.category_open)
    other = await make_ticket(db, ticket_env.requester, ticket_env.category_open)

    raw = await assistant_tools.execute_tool(
        db, ticket_env.member_a, "search_tickets", json.dumps({"mine": True})
    )
    data = parse(raw)

    ids = [t["id"] for t in data["tickets"]]
    assert own.id in ids
    assert other.id not in ids


async def test_search_status_filter_passes_through(db, ticket_env) -> None:
    await make_ticket(db, ticket_env.requester, ticket_env.category_open)

    raw = await assistant_tools.execute_tool(
        db,
        ticket_env.requester,
        "search_tickets",
        json.dumps({"status": "open", "mine": True}),
    )
    data = parse(raw)
    assert all(t["status"] == "open" for t in data["tickets"])


async def test_search_invisible_tickets_never_listed(db, ticket_env) -> None:
    other = await make_ticket(db, ticket_env.requester, ticket_env.category_open)

    raw = await assistant_tools.execute_tool(
        db, ticket_env.member_a, "search_tickets", json.dumps({})
    )
    data = parse(raw)
    assert other.id not in [t["id"] for t in data["tickets"]]


async def test_search_empty_result_is_marker_not_prose(db, ticket_env) -> None:
    raw = await assistant_tools.execute_tool(
        db,
        ticket_env.member_a,
        "search_tickets",
        json.dumps({"query": "zzz-no-such-topic"}),
    )
    data = parse(raw)
    assert data["tickets"] == []


async def test_search_limit_capped_at_20(db, ticket_env) -> None:
    for _ in range(3):
        await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    raw = await assistant_tools.execute_tool(
        db,
        ticket_env.requester,
        "search_tickets",
        json.dumps({"limit": 999}),
    )
    data = parse(raw)
    assert len(data["tickets"]) <= 20


# --- T018: get_my_notifications -------------------------------------------------------


async def _make_notification(db, recipient_id: int, ticket_id: int, message: str, is_read: bool = False):
    from app.models.notification import Notification, NotificationType

    n = Notification(
        recipient_id=recipient_id,
        type=NotificationType.comment,
        message=message,
        ticket_id=ticket_id,
        is_read=is_read,
    )
    db.add(n)
    await db.flush()
    return n


async def test_notifications_returns_unread_count_and_summaries(db, ticket_env) -> None:
    ticket = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    await _make_notification(
        db, ticket_env.requester.id, ticket.id, "A commented on your ticket"
    )
    await _make_notification(
        db, ticket_env.requester.id, ticket.id, "Old read one", is_read=True
    )

    raw = await assistant_tools.execute_tool(
        db, ticket_env.requester, "get_my_notifications", json.dumps({})
    )
    data = parse(raw)

    assert data["unread_count"] == 1
    assert any("A commented" in n["message"] for n in data["notifications"])


async def test_notifications_unread_only_filter(db, ticket_env) -> None:
    ticket = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    await _make_notification(
        db, ticket_env.requester.id, ticket.id, "read note", is_read=True
    )

    raw = await assistant_tools.execute_tool(
        db, ticket_env.requester, "get_my_notifications", json.dumps({"unread_only": True})
    )
    data = parse(raw)
    assert data["notifications"] == []


async def test_notifications_strictly_caller_scoped(db, ticket_env) -> None:
    ticket = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    await _make_notification(
        db, ticket_env.requester.id, ticket.id, "private note"
    )

    raw = await assistant_tools.execute_tool(
        db, ticket_env.member_a, "get_my_notifications", json.dumps({})
    )
    data = parse(raw)
    assert data["notifications"] == []
    assert data["unread_count"] == 0


async def test_tool_definitions_declare_all_read_tools() -> None:
    names = {d["function"]["name"] for d in assistant_tools.TOOL_DEFINITIONS}
    assert {"get_ticket", "search_tickets", "get_my_notifications"} <= names


# --- feature 014 T003: list_categories ------------------------------------------------


async def test_list_categories_returns_active_only(db, ticket_env) -> None:
    from app.models.category import Category

    inactive = Category(name="Legacy Process", is_active=False)
    db.add(inactive)
    await db.flush()

    raw = await assistant_tools.execute_tool(
        db, ticket_env.requester, "list_categories", "{}"
    )
    data = parse(raw)

    names = [c["name"] for c in data["categories"]]
    assert "Legacy Process" not in names  # inactive never exposed (FR-003)
    assert {"Access Request", "Infra Issue"} <= set(names)
    for entry in data["categories"]:
        assert set(entry) == {"id", "name"}


async def test_list_categories_scoped_to_caller_visibility_is_global_marker(
    db, ticket_env
) -> None:
    # Categories are global (feature 002) — any user sees the same active set.
    raw = await assistant_tools.execute_tool(
        db, ticket_env.member_a, "list_categories", "{}"
    )
    data = parse(raw)
    assert {"Access Request", "Infra Issue"} <= {
        c["name"] for c in data["categories"]
    }


async def test_tool_definitions_declare_list_categories() -> None:
    names = {d["function"]["name"] for d in assistant_tools.TOOL_DEFINITIONS}
    assert "list_categories" in names


# --- feature 014 T002/T005: smart-drafting guidance (the filed bug's root
# cause is the instruction layer — assert it deterministically) ------------------------


def test_propose_ticket_guides_inference_not_interrogation() -> None:
    tool = next(
        d
        for d in assistant_tools.TOOL_DEFINITIONS
        if d["function"]["name"] == "propose_ticket"
    )
    description = tool["function"]["description"]
    # The feature-013 wording is the filed bug's root cause — it must be gone.
    assert "ask the user first" not in description
    assert "list_categories" in description
    lowered = description.lower()
    assert "never ask" in lowered or "do not ask" in lowered


def test_system_prompt_declares_priority_inference_rules() -> None:
    prompt = assistant_service._SYSTEM_PROMPT
    assert "critical" in prompt.lower()
    assert "never ask" in prompt.lower() or "do not ask" in prompt.lower()
    # Explicit user values must win over inference (FR-005).
    assert "explicit" in prompt.lower()


# --- T025: propose_comment ------------------------------------------------------------


def _comment_draft(ticket_id: int, body: str = "The fix is deployed.", is_question: bool = False):
    return {
        "tool_call": {
            "name": "propose_comment",
            "arguments": {"ticket_id": ticket_id, "body": body, "is_question": is_question},
        }
    }


async def test_propose_comment_creates_draft_not_comment(db, ticket_env, monkeypatch) -> None:
    from types import SimpleNamespace

    from app.models.ticket_comment import TicketComment
    from sqlalchemy import select

    ticket = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    await ticket_service.assign_ticket(db, ticket.id, ticket_env.member_a.id, ticket_env.leader)
    _enable(monkeypatch)

    async def fake_chat(messages, tools):
        step = _comment_draft(ticket.id)
        return SimpleNamespace(
            content=None,
            tool_calls=[
                SimpleNamespace(
                    call_id="call_1",
                    name=step["tool_call"]["name"],
                    arguments=json.dumps(step["tool_call"]["arguments"]),
                )
            ],
        )

    monkeypatch.setattr(assistant_service, "_chat", fake_chat)
    turn = await assistant_service.send_message(
        db, ticket_env.requester, "tell the assignee the fix is deployed"
    )

    assert turn.pending_action is not None
    assert turn.pending_action.payload["body"] == "The fix is deployed."
    assert turn.pending_action.payload["is_question"] is False

    comments = (await db.execute(select(TicketComment))).scalars().all()
    assert comments == []


async def test_propose_comment_denied_for_invisible_ticket(db, ticket_env, monkeypatch) -> None:
    from types import SimpleNamespace

    ticket = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    _enable(monkeypatch)

    tool_results: list[str] = []
    real_execute = assistant_tools.execute_tool

    async def capturing_execute(db_, user_, name_, args_):
        result = await real_execute(db_, user_, name_, args_)
        tool_results.append(result)
        return result

    monkeypatch.setattr(assistant_service.assistant_tools, "execute_tool", capturing_execute)

    step = _comment_draft(ticket.id, body="sneaky comment")
    state = {"i": 0}

    async def fake_chat(messages, tools):
        state["i"] += 1
        if state["i"] == 1:
            return SimpleNamespace(
                content=None,
                tool_calls=[
                    SimpleNamespace(
                        call_id="call_1",
                        name=step["tool_call"]["name"],
                        arguments=json.dumps(step["tool_call"]["arguments"]),
                    )
                ],
            )
        return SimpleNamespace(content="I cannot help with that ticket.", tool_calls=[])

    monkeypatch.setattr(assistant_service, "_chat", fake_chat)
    turn = await assistant_service.send_message(
        db, ticket_env.member_a, "post a comment on that ticket"
    )

    # The draft was refused (view access checked at DRAFT time); nothing pending.
    assert turn.pending_action is None
    assert any(json.loads(r).get("error") == "ticket_not_visible" for r in tool_results)
    assert "cannot" in turn.assistant_message.content.lower()
