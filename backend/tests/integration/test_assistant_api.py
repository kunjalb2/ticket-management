"""Integration tests: assistant endpoints (feature 013 — T009).

Covers the API contract in contracts/assistant-api.md: auth gate, request
validation, 429 rate limit, 503 degradation, persistence of a turn, refresh
safety via GET, hard delete on new-conversation, and strict per-user
thread scoping (FR-005/FR-008/FR-009/FR-009a/FR-019/FR-022).

The OpenAI SDK is stubbed at `assistant_service._chat` — no live call.
"""

from types import SimpleNamespace
from typing import Any

import pytest

from app.core.config import get_settings
from app.services import assistant_service
from tests.conftest import login_as, make_user


@pytest.fixture
def assistant_enabled(monkeypatch: pytest.MonkeyPatch) -> None:
    """Enable the assistant for the cached settings object (feature 010
    precedence preserved for non-test envs)."""
    settings = get_settings()
    monkeypatch.setattr(
        settings, "openai_api_key", "test-key", raising=False
    )


@pytest.fixture
def assistant_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    """Force the unconfigured state regardless of the developer's personal
    backend/.env (Windows cannot hold an empty env var, so .env.testing's
    empty OPENAI_API_KEY does not mask it)."""
    settings = get_settings()
    monkeypatch.setattr(settings, "openai_api_key", "", raising=False)


@pytest.fixture
def scripted_chat(monkeypatch: pytest.MonkeyPatch):
    """Stub the adapter seam with queued assistant replies."""
    replies: list[str] = []

    def queue(*contents: str) -> None:
        replies.extend(contents)

    async def fake_chat(messages: list[dict[str, Any]], tools: list[Any]):
        content = replies.pop(0) if replies else "Stubbed assistant reply."
        return SimpleNamespace(content=content, tool_calls=[])

    monkeypatch.setattr(assistant_service, "_chat", fake_chat)
    return queue


async def _send(client, content: str):
    return await client.post(
        "/api/assistant/messages", json={"content": content}
    )


# --- auth gate (FR-005/FR-009a prerequisites) ---------------------------------------


async def test_all_endpoints_require_auth(client) -> None:
    assert (await client.get("/api/assistant/messages")).status_code == 401
    assert (await _send(client, "hi")).status_code == 401
    assert (
        await client.delete("/api/assistant/messages")
    ).status_code == 401


# --- request validation --------------------------------------------------------------


async def test_post_rejects_blank_and_oversized(client, db) -> None:
    user = await make_user(db, email="va@example.com")
    await login_as(client, db, user)

    assert (await _send(client, "   ")).status_code == 422
    assert (await _send(client, "x" * 8001)).status_code == 422


# --- degradation (FR-019) ------------------------------------------------------------


async def test_post_unavailable_returns_503_and_persists_nothing(
    client, db, assistant_disabled
) -> None:
    user = await make_user(db, email="unavail@example.com")
    await login_as(client, db, user)

    response = await _send(client, "hello?")
    assert response.status_code == 503

    listing = await client.get("/api/assistant/messages")
    assert listing.status_code == 200
    assert listing.json() == {"messages": [], "pending_action": None}


# --- happy path + refresh safety (FR-007/FR-008) --------------------------------------


async def test_post_happy_path_and_get_round_trip(
    client, db, assistant_enabled, scripted_chat
) -> None:
    user = await make_user(db, email="happy@example.com")
    await login_as(client, db, user)
    scripted_chat("Ticket 42 is in progress.")

    response = await _send(client, "what is ticket 42 status?")
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["user_message"]["content"] == "what is ticket 42 status?"
    assert body["assistant_message"]["content"] == "Ticket 42 is in progress."
    assert body["pending_action"] is None

    # Refresh safety: a fresh GET re-serves the stored thread (FR-008).
    listing = await client.get("/api/assistant/messages")
    messages = listing.json()["messages"]
    assert [m["role"] for m in messages] == ["user", "assistant"]
    assert messages[0]["content"] == "what is ticket 42 status?"


# --- rate limit (FR-022) -------------------------------------------------------------


async def test_post_rate_limited_after_max_messages(
    client, db, assistant_enabled, scripted_chat
) -> None:
    user = await make_user(db, email="ratelimit@example.com")
    await login_as(client, db, user)

    for i in range(assistant_service.RATE_LIMIT_MAX_MESSAGES):
        response = await _send(client, f"message {i}")
        assert response.status_code == 201, response.text

    rejected = await _send(client, "one too many")
    assert rejected.status_code == 429

    # Nothing persisted for the rejected message.
    listing = await client.get("/api/assistant/messages")
    messages = listing.json()["messages"]
    assert len(messages) == 2 * assistant_service.RATE_LIMIT_MAX_MESSAGES
    assert all(m["content"] != "one too many" for m in messages)


# --- new conversation (FR-009, clarify Q5) ---------------------------------------------


async def test_delete_hard_deletes_thread(client, db, assistant_enabled, scripted_chat) -> None:
    user = await make_user(db, email="delete@example.com")
    await login_as(client, db, user)

    assert (await _send(client, "remember this")).status_code == 201
    assert (await client.delete("/api/assistant/messages")).status_code == 204

    listing = await client.get("/api/assistant/messages")
    assert listing.json() == {"messages": [], "pending_action": None}


# --- per-user scoping (FR-009a, clarify Q1) -------------------------------------------


async def test_threads_are_strictly_per_user(
    client, db, assistant_enabled, scripted_chat
) -> None:
    user_a = await make_user(db, email="scope.a@example.com")
    user_b = await make_user(db, email="scope.b@example.com")
    await login_as(client, db, user_a)
    await _send(client, "only A can see this")
    await client.post("/api/auth/logout")

    await login_as(client, db, user_b)
    listing = await client.get("/api/assistant/messages")
    assert listing.json() == {"messages": [], "pending_action": None}


# --- feature 014 T002: one-prompt ticket draft (the filed bug) ------------------------


async def test_one_prompt_ticket_draft_with_inferred_category_and_priority(
    client, db, assistant_enabled, ticket_env, monkeypatch
) -> None:
    """Filed-bug regression (feature 014 SC-001): "raise a new ticket as I am
    unable to login to client crm even if connected to VPN" must produce a
    complete, ready-to-confirm draft in ONE turn — category grounded via
    `list_categories`, priority critical (work-blocking) — with the model
    never needing to ask for category or priority. No ticket is created
    before confirmation (FR-011)."""
    import json as json_mod

    from sqlalchemy import func, select

    from app.models.ticket import Ticket
    from app.services import assistant_tools as tools

    user = await make_user(db, email="smart.draft@example.com")
    await login_as(client, db, user)

    tool_results: list[tuple[str, str]] = []
    real_execute = tools.execute_tool

    async def capturing_execute(db_, user_, name_, args_):
        result = await real_execute(db_, user_, name_, args_)
        tool_results.append((name_, result))
        return result

    monkeypatch.setattr(
        assistant_service.assistant_tools, "execute_tool", capturing_execute
    )

    state = {"i": 0}

    async def inferencing_chat(messages, tools_):
        # The model grounds on list_categories, then proposes a COMPLETE
        # inferred draft — exactly what the rewritten guidance mandates.
        state["i"] += 1
        if state["i"] == 1:
            return SimpleNamespace(
                content=None,
                tool_calls=[
                    SimpleNamespace(
                        call_id="call_1", name="list_categories", arguments="{}"
                    )
                ],
            )
        if state["i"] == 2:
            return SimpleNamespace(
                content=None,
                tool_calls=[
                    SimpleNamespace(
                        call_id="call_2",
                        name="propose_ticket",
                        arguments=json_mod.dumps(
                            {
                                "description": (
                                    "User is unable to login to the client CRM even "
                                    "when connected to the VPN — blocked from work."
                                ),
                                "category_id": ticket_env.category_approval.id,
                                "priority": "critical",
                            }
                        ),
                    )
                ],
            )
        return SimpleNamespace(
            content=(
                "Here is your draft ticket — access issue, critical priority. "
                "Confirm and I will create it."
            ),
            tool_calls=[],
        )

    monkeypatch.setattr(assistant_service, "_chat", inferencing_chat)

    response = await _send(
        client,
        "raise a new ticket as I am unable to login to client crm "
        "even if connected to VPN",
    )
    assert response.status_code == 201, response.text
    body = response.json()

    # Complete draft, ready to confirm — no follow-up question turn.
    pending = body["pending_action"]
    assert pending is not None
    assert pending["kind"] == "create_ticket"
    assert pending["payload"]["priority"] == "critical"
    assert pending["payload"]["category_id"] == ticket_env.category_approval.id
    assert pending["payload"]["description"]

    # The model grounded on the real category list (one list_categories call
    # that actually returned the active categories — not an unknown-tool error).
    category_results = [
        json_mod.loads(result)
        for name, result in tool_results
        if name == "list_categories"
    ]
    assert len(category_results) == 1
    grounded_names = {c["name"] for c in category_results[0]["categories"]}
    assert "Access Request" in grounded_names
    assert "Infra Issue" in grounded_names

    # Confirmation gate intact: NOTHING was written yet (FR-011).
    count = (
        await db.execute(select(func.count()).select_from(Ticket))
    ).scalar_one()
    assert count == 0


# --- feature 014 T008: deterministic cancel + comment-from-context --------------------


async def test_cancel_turn_voids_pending_without_model_call(
    client, db, assistant_enabled, ticket_env, monkeypatch
) -> None:
    """The PendingActionCard's Cancel button sends "cancel" — the turn must
    void the draft with an honest reply and NO model invocation."""
    import json as json_mod

    user = ticket_env.requester
    await login_as(client, db, user)

    from tests.conftest import make_ticket

    ticket = await make_ticket(db, user, ticket_env.category_open)

    model_calls = {"n": 0}

    async def proposing_chat(messages, tools_):
        model_calls["n"] += 1
        if model_calls["n"] == 1:
            return SimpleNamespace(
                content=None,
                tool_calls=[
                    SimpleNamespace(
                        call_id="call_1",
                        name="propose_comment",
                        arguments=json_mod.dumps(
                            {
                                "ticket_id": ticket.id,
                                "body": "Restarted the VPN, still failing.",
                                "is_question": False,
                            }
                        ),
                    )
                ],
            )
        return SimpleNamespace(
            content="Here is your draft comment — confirm to post it.",
            tool_calls=[],
        )

    monkeypatch.setattr(assistant_service, "_chat", proposing_chat)

    draft = await _send(client, "post a comment saying I restarted the VPN")
    assert draft.status_code == 201, draft.text
    assert draft.json()["pending_action"] is not None
    calls_after_draft = model_calls["n"]

    cancel = await _send(client, "cancel")
    assert cancel.status_code == 201, cancel.text
    body = cancel.json()
    assert body["pending_action"] is None
    assert "drop" in body["assistant_message"]["content"].lower()
    # Deterministic: the cancel turn involved zero model invocations.
    assert model_calls["n"] == calls_after_draft

    listing = await client.get("/api/assistant/messages")
    assert listing.json()["pending_action"] is None


async def test_comment_draft_targets_context_ticket_without_asking(
    client, db, assistant_enabled, ticket_env, monkeypatch
) -> None:
    """US2 SC: after discussing ticket N, "post a comment saying …" must
    draft against that ticket — no "which ticket?" question."""
    import json as json_mod

    from sqlalchemy import select

    from app.models.ticket_comment import TicketComment

    user = ticket_env.requester
    await login_as(client, db, user)

    from tests.conftest import make_ticket

    ticket = await make_ticket(db, user, ticket_env.category_open)

    steps = [
        {"tool_call": {"name": "get_ticket", "arguments": {"ticket_id": ticket.id}}},
        {"reply": f"Ticket #{ticket.id} is open with medium priority."},
        {
            "tool_call": {
                "name": "propose_comment",
                "arguments": {
                    "ticket_id": ticket.id,
                    "body": "I restarted the VPN and it still fails.",
                    "is_question": False,
                },
            }
        },
        {"reply": "Draft comment on ticket — confirm to post it."},
    ]
    state = {"i": 0}

    async def contextual_chat(messages, tools_):
        i = min(state["i"], len(steps) - 1)
        state["i"] += 1
        step = steps[i]
        if "tool_call" in step:
            return SimpleNamespace(
                content=None,
                tool_calls=[
                    SimpleNamespace(
                        call_id=f"call_{i}",
                        name=step["tool_call"]["name"],
                        arguments=json_mod.dumps(step["tool_call"]["arguments"]),
                    )
                ],
            )
        return SimpleNamespace(content=step["reply"], tool_calls=[])

    monkeypatch.setattr(assistant_service, "_chat", contextual_chat)

    # Turn 1: establish the ticket in the conversation context.
    first = await _send(client, f"what is the status of ticket {ticket.id}?")
    assert first.status_code == 201, first.text

    # Turn 2: context-implied comment target — resolved, not asked.
    second = await _send(
        client, "post a comment saying I restarted the VPN and it still fails"
    )
    assert second.status_code == 201, second.text
    body = second.json()
    pending = body["pending_action"]
    assert pending is not None
    assert pending["kind"] == "add_comment"
    assert pending["payload"]["ticket_id"] == ticket.id
    assert pending["payload"]["body"] == "I restarted the VPN and it still fails."

    lowered = body["assistant_message"]["content"].lower()
    assert "which ticket" not in lowered

    # Nothing posted yet (FR-011).
    comments = (await db.execute(select(TicketComment))).scalars().all()
    assert comments == []
