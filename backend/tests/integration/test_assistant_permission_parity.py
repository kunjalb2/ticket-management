"""Integration tests: assistant permission parity (feature 013 — T012).

The assistant's answers must reveal exactly what the existing UI reveals
(FR-002, SC-002). With the model scripted at the `_chat` seam, these tests
verify the loop wiring end-to-end: the model gets a `not_visible`/
`not_found` tool marker (never ticket fields), and the persisted reply
follows it.

Grounding rule tests that depend on real model behavior (ambiguous
references produce a clarifying question) are covered by the system prompt
(T014) and quickstart scenario 3, not by scripted stubs.
"""

import json
from typing import Any

import pytest

from app.core.config import get_settings
from app.services import assistant_service
from tests.conftest import login_as, make_ticket, make_user


@pytest.fixture
def parity_env(monkeypatch: pytest.MonkeyPatch):
    """Enable the assistant and record every message list the model sees."""
    settings = get_settings()
    monkeypatch.setattr(settings, "openai_api_key", "test-key", raising=False)
    seen: list[list[dict[str, Any]]] = []

    def script(steps: list[dict[str, Any]] | str) -> None:
        script.steps = steps if isinstance(steps, list) else [{"reply": steps}]

    script.steps: list[dict[str, Any]] = []  # type: ignore[attr-defined]

    async def fake_chat(messages: list[dict[str, Any]], tools: list[Any]):
        seen.append([dict(m) for m in messages])
        step = script.steps[min(len(seen) - 1, len(script.steps) - 1)]
        if "tool_call" in step:
            return _result_with_tool_call(step["tool_call"])
        return _result_with_content(step["reply"])

    monkeypatch.setattr(assistant_service, "_chat", fake_chat)
    script.seen = seen  # type: ignore[attr-defined]
    return script


def _result_with_content(content: str):
    from types import SimpleNamespace

    return SimpleNamespace(content=content, tool_calls=[])


def _result_with_tool_call(call: dict[str, Any]):
    from types import SimpleNamespace

    return SimpleNamespace(
        content=None,
        tool_calls=[
            SimpleNamespace(
                call_id="call_1",
                name=call["name"],
                arguments=json.dumps(call["arguments"]),
            )
        ],
    )


async def _tool_messages(seen) -> list[str]:
    return [
        m["content"]
        for batch in seen
        for m in batch
        if m["role"] == "tool"
    ]


async def test_status_question_grounded_answer(client, db, parity_env, ticket_env) -> None:
    ticket = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    await login_as(client, db, ticket_env.requester)
    parity_env(
        [
            {"tool_call": {"name": "get_ticket", "arguments": {"ticket_id": ticket.id}}},
            {"reply": f"Ticket {ticket.id} is open with medium priority."},
        ]
    )

    response = await client.post(
        "/api/assistant/messages",
        json={"content": f"what is the status of ticket {ticket.id}?"},
    )
    assert response.status_code == 201, response.text
    assert "open" in response.json()["assistant_message"]["content"]

    tool_payloads = await _tool_messages(parity_env.seen)
    assert tool_payloads and json.loads(tool_payloads[0])["found"] is True


async def test_invisible_ticket_never_revealed(client, db, parity_env, ticket_env) -> None:
    ticket = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    # member_a (Support) cannot see the Operations requester's ticket.
    await login_as(client, db, ticket_env.member_a)
    parity_env(
        [
            {"tool_call": {"name": "get_ticket", "arguments": {"ticket_id": ticket.id}}},
            {"reply": "I cannot help with that ticket."},
        ]
    )

    response = await client.post(
        "/api/assistant/messages",
        json={"content": f"tell me about ticket {ticket.id}"},
    )
    assert response.status_code == 201, response.text
    answer = response.json()["assistant_message"]["content"]
    assert "cannot help" in answer
    # Zero ticket details anywhere the model touched (FR-002).
    tool_payloads = await _tool_messages(parity_env.seen)
    assert tool_payloads == [json.dumps({"found": False, "reason": "not_visible"})]


async def test_nonexistent_ticket_reports_not_found(client, db, parity_env, ticket_env) -> None:
    await login_as(client, db, ticket_env.requester)
    parity_env(
        [
            {"tool_call": {"name": "get_ticket", "arguments": {"ticket_id": 999999}}},
            {"reply": "No matching ticket was found."},
        ]
    )

    response = await client.post(
        "/api/assistant/messages",
        json={"content": "what about ticket 999999?"},
    )
    assert response.status_code == 201, response.text
    tool_payloads = await _tool_messages(parity_env.seen)
    assert tool_payloads == [json.dumps({"found": False, "reason": "not_found"})]
    assert "No matching ticket" in response.json()["assistant_message"]["content"]


async def test_find_flow_matches_ticket_list(client, db, parity_env, ticket_env) -> None:
    from tests.conftest import make_ticket

    own = await make_ticket(db, ticket_env.member_a, ticket_env.category_open)
    await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    await login_as(client, db, ticket_env.member_a)
    parity_env(
        [
            {"tool_call": {"name": "search_tickets", "arguments": {"mine": True}}},
            {"reply": "Here are your open tickets."},
        ]
    )

    response = await client.post(
        "/api/assistant/messages",
        json={"content": "show my open tickets"},
    )
    assert response.status_code == 201, response.text

    # Parity: the tool result must equal the ticket list endpoint's view
    # for the same user (FR-011).
    listed = await client.get("/api/tickets")
    listed_ids = [t["id"] for t in listed.json()["items"]] if isinstance(
        listed.json(), dict
    ) else [t["id"] for t in listed.json()]

    tool_payloads = await _tool_messages(parity_env.seen)
    tool_ids = [t["id"] for t in json.loads(tool_payloads[0])["tickets"]]
    assert tool_ids == [own.id]
    assert listed_ids == [own.id]


async def test_notifications_parity(client, db, parity_env, ticket_env) -> None:
    from tests.conftest import make_ticket

    ticket = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    from app.models.notification import Notification, NotificationType

    db.add(
        Notification(
            recipient_id=ticket_env.requester.id,
            type=NotificationType.comment,
            message="B commented on your ticket",
            ticket_id=ticket.id,
            is_read=False,
        )
    )
    await db.flush()

    await login_as(client, db, ticket_env.requester)
    parity_env(
        [
            {"tool_call": {"name": "get_my_notifications", "arguments": {}}},
            {"reply": "You have 1 unread notification."},
        ]
    )

    response = await client.post(
        "/api/assistant/messages",
        json={"content": "any unread notifications?"},
    )
    assert response.status_code == 201, response.text
    assert "1 unread" in response.json()["assistant_message"]["content"]

    # Parity with the notifications endpoints (FR-012).
    unread = await client.get("/api/notifications/unread-count")
    assert unread.json()["unread_count"] == 1

    tool_payloads = await _tool_messages(parity_env.seen)
    tool_data = json.loads(tool_payloads[0])
    assert tool_data["unread_count"] == 1
    assert all(n["message"] == "B commented on your ticket" for n in tool_data["notifications"])
