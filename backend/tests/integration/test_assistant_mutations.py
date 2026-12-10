"""Integration tests: assistant-driven mutations (feature 013 — T022).

Every write through the assistant must be: (a) preceded by an explicit
user confirmation of the exact content (FR-014), (b) byte-identical in
audit effect to the same UI action (FR-004/FR-016/FR-017), and (c) voided
by any unrelated interleaved message (research D3).
"""

import json
from typing import Any

import pytest

from app.core.config import get_settings
from app.services import assistant_service
from tests.conftest import login_as, make_ticket, make_user


@pytest.fixture
def mutations_env(monkeypatch: pytest.MonkeyPatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "openai_api_key", "test-key", raising=False)
    seen: list[list[dict[str, Any]]] = []

    def script(steps: list[dict[str, Any]]) -> None:
        script.steps = steps

    script.steps: list[dict[str, Any]] = []  # type: ignore[attr-defined]

    async def fake_chat(messages: list[dict[str, Any]], tools: list[Any]):
        seen.append([dict(m) for m in messages])
        if not script.steps:
            return _result_with_content("Okay.")
        step = script.steps.pop(0)
        if "tool_call" in step:
            from types import SimpleNamespace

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
        return _result_with_content(step["reply"])

    monkeypatch.setattr(assistant_service, "_chat", fake_chat)
    script.seen = seen  # type: ignore[attr-defined]
    return script


def _result_with_content(content: str):
    from types import SimpleNamespace

    return SimpleNamespace(content=content, tool_calls=[])


def _propose(description: str, category_id: int) -> dict[str, Any]:
    return {
        "tool_call": {
            "name": "propose_ticket",
            "arguments": {
                "description": description,
                "category_id": category_id,
                "priority": "medium",
            },
        }
    }


async def test_confirmed_ticket_is_audit_identical_to_ui_create(
    client, db, mutations_env, ticket_env
) -> None:
    from app.models.ticket_history import TicketHistory
    from sqlalchemy import select

    await login_as(client, db, ticket_env.requester)

    # 1. Draft through the assistant.
    mutations_env(
        [
            _propose("Broken printer in front office", ticket_env.category_open.id),
            {"reply": "Draft ready — shall I create it?"},
        ]
    )
    draft = await client.post(
        "/api/assistant/messages",
        json={"content": "create a ticket for a broken printer in the front office"},
    )
    assert draft.status_code == 201, draft.text
    assert draft.json()["pending_action"] is not None
    assert (
        draft.json()["pending_action"]["payload"]["description"]
        == "Broken printer in front office"
    )

    # 2. Confirm.
    confirm = await client.post(
        "/api/assistant/messages", json={"content": "yes"}
    )
    assert confirm.status_code == 201, confirm.text
    content = confirm.json()["assistant_message"]["content"]
    assert "created ticket #" in content.lower()
    assert confirm.json()["pending_action"] is None

    ticket_id = int(content.split("#")[1].split(" ")[0])

    # 3. Audit parity: same payload created via the UI endpoint must leave
    # identical history rows (FR-004/FR-016).
    ui_created = await client.post(
        "/api/tickets",
        json={
            "description": "Broken printer in front office",
            "category_id": ticket_env.category_open.id,
            "priority": "medium",
        },
    )
    assert ui_created.status_code == 201, ui_created.text
    ui_id = ui_created.json()["id"]

    rows = (
        await db.execute(
            select(TicketHistory)
            .where(TicketHistory.ticket_id.in_([ticket_id, ui_id]))
            .order_by(TicketHistory.ticket_id)
        )
    ).scalars().all()
    assistant_rows = [r for r in rows if r.ticket_id == ticket_id]
    ui_rows = [r for r in rows if r.ticket_id == ui_id]
    assert [(r.event_type.value, r.to_status.value if r.to_status else None, r.detail)
            for r in assistant_rows] == \
           [(r.event_type.value, r.to_status.value if r.to_status else None, r.detail)
            for r in ui_rows]


async def test_execution_failure_relayed_and_nothing_created(
    client, db, mutations_env, ticket_env
) -> None:
    from app.models.ticket import Ticket
    from sqlalchemy import select

    # Category inactive at execution time → the write must fail honestly.
    ticket_env.category_open.is_active = False
    await db.flush()

    await login_as(client, db, ticket_env.requester)
    mutations_env(
        [
            _propose("Broken printer", ticket_env.category_open.id),
            {"reply": "Draft ready — confirm?"},
        ]
    )
    await client.post(
        "/api/assistant/messages", json={"content": "make a ticket"}
    )
    confirm = await client.post(
        "/api/assistant/messages", json={"content": "confirm"}
    )
    assert confirm.status_code == 201, confirm.text
    assert "failed" in confirm.json()["assistant_message"]["content"].lower()

    tickets = (
        await db.execute(select(Ticket).where(Ticket.created_by == ticket_env.requester.id))
    ).scalars().all()
    assert tickets == []
    # Pending action gone — user can re-request cleanly.
    assert confirm.json()["pending_action"] is None


async def test_unrelated_message_then_yes_confirms_nothing(
    client, db, mutations_env, ticket_env
) -> None:
    from app.models.ticket import Ticket
    from sqlalchemy import select

    await login_as(client, db, ticket_env.requester)
    mutations_env(
        [
            _propose("Broken printer", ticket_env.category_open.id),
            {"reply": "Draft ready — confirm?"},
        ]
    )
    await client.post(
        "/api/assistant/messages", json={"content": "make a ticket"}
    )

    # Unrelated interleaved question voids the draft (research D3).
    mutations_env([{"reply": "Ticket 5 is in progress."}])
    side = await client.post(
        "/api/assistant/messages",
        json={"content": "what is ticket 5?"},
    )
    assert side.status_code == 201

    # The later "yes" confirms nothing (stale-yes rule).
    mutations_env([{"reply": "There is nothing pending to confirm."}])
    yes = await client.post("/api/assistant/messages", json={"content": "yes"})
    assert yes.status_code == 201

    tickets = (
        await db.execute(select(Ticket).where(Ticket.created_by == ticket_env.requester.id))
    ).scalars().all()
    assert tickets == []


async def test_missing_required_fields_asked_not_guessed(
    client, db, mutations_env, ticket_env
) -> None:
    """With details incomplete, the model must ask — the draft tool call
    never happens (Story 4 acceptance 2; scripted as the model's turn)."""
    await login_as(client, db, ticket_env.requester)
    mutations_env(
        [
            {"reply": "Which category does this belong to, and how urgent is it?"},
        ]
    )
    response = await client.post(
        "/api/assistant/messages",
        json={"content": "create a ticket"},
    )
    assert response.status_code == 201
    assert response.json()["pending_action"] is None
    assert "category" in response.json()["assistant_message"]["content"].lower()


# --- T026: comment flow ---------------------------------------------------------------


def _propose_comment(ticket_id: int, body: str, is_question: bool = False) -> dict[str, Any]:
    return {
        "tool_call": {
            "name": "propose_comment",
            "arguments": {"ticket_id": ticket_id, "body": body, "is_question": is_question},
        }
    }


async def test_confirmed_comment_matches_composer_effects(
    client, db, mutations_env, ticket_env
) -> None:
    from app.models.notification import Notification
    from app.models.ticket_comment import TicketComment
    from sqlalchemy import select

    ticket = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    from app.services import ticket_service

    await ticket_service.assign_ticket(
        db, ticket.id, ticket_env.member_a.id, ticket_env.leader
    )

    await login_as(client, db, ticket_env.requester)
    mutations_env(
        [
            _propose_comment(ticket.id, "The fix is deployed."),
            {"reply": "Ready to post — confirm?"},
        ]
    )
    draft = await client.post(
        "/api/assistant/messages",
        json={"content": "post a comment on the ticket saying the fix is deployed"},
    )
    assert draft.status_code == 201, draft.text
    assert draft.json()["pending_action"]["kind"] == "add_comment"

    confirm = await client.post("/api/assistant/messages", json={"content": "post it"})
    assert confirm.status_code == 201, confirm.text
    assert "posted your comment" in confirm.json()["assistant_message"]["content"].lower()

    comment = (
        await db.execute(select(TicketComment).where(TicketComment.ticket_id == ticket.id))
    ).scalars().one()
    assert comment.author_id == ticket_env.requester.id
    assert comment.body == "The fix is deployed."
    assert comment.is_question is False

    # Participant notification identical to the composer (FR-017).
    notifications = (
        await db.execute(
            select(Notification).where(Notification.recipient_id == ticket_env.member_a.id)
        )
    ).scalars().all()
    assert any(n.ticket_id == ticket.id for n in notifications)


async def test_question_flag_recorded_when_user_indicates_question(
    client, db, mutations_env, ticket_env
) -> None:
    from app.models.ticket_comment import TicketComment
    from sqlalchemy import select

    ticket = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    await login_as(client, db, ticket_env.requester)
    mutations_env(
        [
            _propose_comment(ticket.id, "Has the hardware been ordered?", True),
            {"reply": "Ready to ask — confirm?"},
        ]
    )
    await client.post(
        "/api/assistant/messages",
        json={"content": "ask the assignee if the hardware has been ordered"},
    )
    await client.post("/api/assistant/messages", json={"content": "yes"})

    comment = (
        await db.execute(select(TicketComment).where(TicketComment.ticket_id == ticket.id))
    ).scalars().one()
    assert comment.is_question is True


async def test_change_request_updates_draft_not_post(client, db, mutations_env, ticket_env) -> None:
    from app.models.ticket_comment import TicketComment
    from sqlalchemy import select

    ticket = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    await login_as(client, db, ticket_env.requester)
    mutations_env(
        [
            _propose_comment(ticket.id, "Original text."),
            {"reply": "Ready to post — confirm?"},
        ]
    )
    await client.post("/api/assistant/messages", json={"content": "post a comment"})

    # "Change it to …" voids the old draft; the model re-drafts (Story 5
    # acceptance 4 — updated draft, re-confirmation, no premature post).
    mutations_env(
        [
            _propose_comment(ticket.id, "Updated text."),
            {"reply": "Updated — confirm the new wording?"},
        ]
    )
    change = await client.post(
        "/api/assistant/messages",
        json={"content": "actually, change it to say the order shipped"},
    )
    assert change.status_code == 201
    assert change.json()["pending_action"]["payload"]["body"] == "Updated text."

    comments = (
        await db.execute(select(TicketComment).where(TicketComment.ticket_id == ticket.id))
    ).scalars().all()
    assert comments == []

    # New confirmation posts the UPDATED content only.
    await client.post("/api/assistant/messages", json={"content": "yes"})
    comments = (
        await db.execute(select(TicketComment).where(TicketComment.ticket_id == ticket.id))
    ).scalars().all()
    assert [c.body for c in comments] == ["Updated text."]


async def test_comment_on_invisible_ticket_declined(
    client, db, mutations_env, ticket_env
) -> None:
    from app.models.ticket_comment import TicketComment
    from sqlalchemy import select

    ticket = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    await login_as(client, db, ticket_env.member_a)
    mutations_env(
        [
            _propose_comment(ticket.id, "sneaky"),
            {"reply": "I cannot help with that ticket."},
        ]
    )
    response = await client.post(
        "/api/assistant/messages",
        json={"content": "comment on that ticket"},
    )
    assert response.status_code == 201
    assert "cannot" in response.json()["assistant_message"]["content"].lower()
    assert response.json()["pending_action"] is None

    comments = (
        await db.execute(select(TicketComment).where(TicketComment.ticket_id == ticket.id))
    ).scalars().all()
    assert comments == []
