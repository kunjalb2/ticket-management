"""Assistant service core unit tests (feature 013 — T002).

Covers the foundational conversation pipeline: per-user thread store (one
thread = all rows for the user, research D4), hard-delete "new conversation"
(clarify Q5), rate limit counted from stored user messages (research D5),
30 s turn budget with an honest persisted failure (FR-023), and 503-style
degradation when the reused `openai_api_key` is empty (FR-019, research D7).

The OpenAI SDK is stubbed at the `assistant_service._chat` module seam —
no live API call ever happens (research D8, mirroring feature 004's
`_factory` seam).
"""

import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy import select

from app.models.assistant import AssistantMessage
from app.models.user import User
from app.services import assistant_service, assistant_tools
from tests.helpers import make_user


def _patch_settings(monkeypatch: pytest.MonkeyPatch, api_key: str) -> None:
    settings = SimpleNamespace(openai_api_key=api_key)
    monkeypatch.setattr(assistant_service, "get_settings", lambda: settings)


def _patch_chat(monkeypatch: pytest.MonkeyPatch, replies: list[str]) -> list[list[dict[str, Any]]]:
    """Stub the adapter seam; records the message lists it was called with."""
    calls: list[list[dict[str, Any]]] = []

    async def fake_chat(messages: list[dict[str, Any]], tools: list[dict[str, Any]]):
        calls.append(messages)
        return SimpleNamespace(content=replies[len(calls) - 1], tool_calls=[])

    monkeypatch.setattr(assistant_service, "_chat", fake_chat)
    return calls


async def _append_user_message(
    db, user: User, content: str, minutes_ago: int = 0
) -> None:
    msg = AssistantMessage(
        user_id=user.id,
        role="user",
        content=content,
        created_at=datetime.now(UTC).replace(tzinfo=None)
        - timedelta(minutes=minutes_ago),
    )
    db.add(msg)
    await db.flush()


# --- thread store -------------------------------------------------------------------


async def test_thread_is_all_rows_for_user_ordered(db) -> None:
    user = await make_user(db, email="thread.a@example.com")
    other = await make_user(db, email="thread.b@example.com")
    await _append_user_message(db, user, "first")
    await _append_user_message(db, other, "not mine")
    await _append_user_message(db, user, "second")

    thread = await assistant_service.get_thread(db, user)
    assert [m.content for m in thread] == ["first", "second"]


async def test_new_conversation_hard_deletes_all_rows(db) -> None:
    user = await make_user(db, email="thread.c@example.com")
    await _append_user_message(db, user, "old one")
    await _append_user_message(db, user, "old two")

    await assistant_service.new_conversation(db, user)

    remaining = (
        (await db.execute(select(AssistantMessage).where(AssistantMessage.user_id == user.id)))
        .scalars()
        .all()
    )
    assert remaining == []


# --- rate limit (research D5) -------------------------------------------------------


async def test_rate_limit_counts_only_messages_inside_window(db) -> None:
    user = await make_user(db, email="ratelimit.a@example.com")
    await _append_user_message(db, user, "old", minutes_ago=5)
    # MAX-1 inside the window → the next send is still allowed.
    for i in range(assistant_service.RATE_LIMIT_MAX_MESSAGES - 1):
        await _append_user_message(db, user, f"recent {i}")

    assert await assistant_service.is_rate_limited(db, user) is False

    await _append_user_message(db, user, "fills the window")
    assert await assistant_service.is_rate_limited(db, user) is True


async def test_send_message_at_limit_raises_without_persisting(
    db, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await make_user(db, email="ratelimit.b@example.com")
    _patch_settings(monkeypatch, api_key="sk-test")
    for i in range(assistant_service.RATE_LIMIT_MAX_MESSAGES):
        await _append_user_message(db, user, f"recent {i}")
    # Window already full — the next send is rejected.

    with pytest.raises(assistant_service.AssistantRateLimited):
        await assistant_service.send_message(db, user, "should be rejected")

    # Nothing persisted for the rejected message (FR-022).
    thread = await assistant_service.get_thread(db, user)
    assert len(thread) == assistant_service.RATE_LIMIT_MAX_MESSAGES
    assert thread[-1].content != "should be rejected"


# --- degradation (FR-019, research D7) ----------------------------------------------


async def test_send_message_without_api_key_raises_and_persists_nothing(
    db, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await make_user(db, email="degraded@example.com")
    _patch_settings(monkeypatch, api_key="")

    with pytest.raises(assistant_service.AssistantUnavailable):
        await assistant_service.send_message(db, user, "hello?")

    assert await assistant_service.get_thread(db, user) == []


# --- turn loop ----------------------------------------------------------------------


async def test_send_message_persists_user_and_assistant_messages(
    db, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await make_user(db, email="turn.a@example.com")
    _patch_settings(monkeypatch, api_key="sk-test")
    calls = _patch_chat(monkeypatch, replies=["Here is what I found."])

    turn = await assistant_service.send_message(db, user, "what is ticket 42?")

    assert turn.user_message.content == "what is ticket 42?"
    assert turn.assistant_message.content == "Here is what I found."
    assert turn.pending_action is None

    thread = await assistant_service.get_thread(db, user)
    assert [m.role for m in thread] == ["user", "assistant"]

    # The model sees a system prompt plus the conversation window.
    sent = calls[0]
    assert sent[0]["role"] == "system"
    assert sent[-1] == {"role": "user", "content": "what is ticket 42?"}


async def test_send_message_respects_reasoning_window(
    db, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await make_user(db, email="turn.b@example.com")
    _patch_settings(monkeypatch, api_key="sk-test")
    for i in range(assistant_service.REASONING_WINDOW_MESSAGES + 10):
        # Outside the rate window — this test is about the reasoning window.
        await _append_user_message(db, user, f"old {i}", minutes_ago=10)
    calls = _patch_chat(monkeypatch, replies=["ok"])

    await assistant_service.send_message(db, user, "newest")

    # System prompt + bounded recent window + the new message only (FR-024).
    assert len(calls[0]) <= assistant_service.REASONING_WINDOW_MESSAGES + 2
    assert calls[0][-1]["content"] == "newest"


async def test_tool_loop_pairs_tool_messages_with_tool_calls(
    db, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regression (bug assistant-tool-message-400): the follow-up assistant
    message must echo the requested `tool_calls` and every `role:"tool"`
    message must carry the matching `tool_call_id` — otherwise the OpenAI
    API rejects the second completion of the turn with a 400 ("messages
    with role 'tool' must be a response to a preceeding message with
    'tool_calls'")."""
    user = await make_user(db, email="turn.pairing@example.com")
    _patch_settings(monkeypatch, api_key="sk-test")

    calls: list[list[dict[str, Any]]] = []

    async def fake_chat(messages: list[dict[str, Any]], tools: list[dict[str, Any]]):
        calls.append(messages)
        if len(calls) == 1:
            return SimpleNamespace(
                content=None,
                tool_calls=[
                    SimpleNamespace(
                        call_id="call_abc",
                        name="get_my_notifications",
                        arguments=json.dumps({"limit": 5}),
                    )
                ],
            )
        return SimpleNamespace(content="You have no notifications.", tool_calls=[])

    monkeypatch.setattr(assistant_service, "_chat", fake_chat)

    turn = await assistant_service.send_message(db, user, "any notifications?")

    assert turn.assistant_message.content == "You have no notifications."
    assert len(calls) == 2
    second = calls[1]

    # Every tool message is immediately preceded by an assistant message
    # carrying the same tool-call id in its echoed tool_calls array.
    tool_indexes = [i for i, m in enumerate(second) if m["role"] == "tool"]
    assert tool_indexes, "the tool result must be sent back to the model"
    for idx in tool_indexes:
        preceding = second[idx - 1]
        assert preceding["role"] == "assistant"
        echoed_ids = {tc["id"] for tc in preceding["tool_calls"]}
        assert second[idx]["tool_call_id"] in echoed_ids
        assert second[idx]["content"]  # non-empty JSON tool result
    # The echo itself is present exactly once, in OpenAI's expected shape.
    echo = second[tool_indexes[0] - 1]
    assert echo["tool_calls"] == [
        {
            "id": "call_abc",
            "type": "function",
            "function": {
                "name": "get_my_notifications",
                "arguments": '{"limit": 5}',
            },
        }
    ]


async def test_turn_budget_expiry_persists_honest_failure(
    db, monkeypatch: pytest.MonkeyPatch
) -> None:
    import asyncio

    user = await make_user(db, email="turn.c@example.com")
    _patch_settings(monkeypatch, api_key="sk-test")
    monkeypatch.setattr(assistant_service, "TURN_BUDGET_SECONDS", 0.05)

    async def slow_chat(messages, tools):
        await asyncio.sleep(0.5)
        raise AssertionError("should have been cancelled by the turn budget")

    monkeypatch.setattr(assistant_service, "_chat", slow_chat)

    turn = await assistant_service.send_message(db, user, "slow question")

    # FR-023: honest failure persisted as the assistant message — never a
    # fabricated answer, never an exception escaping to the router.
    assert "could not" in turn.assistant_message.content.lower()
    thread = await assistant_service.get_thread(db, user)
    assert [m.role for m in thread] == ["user", "assistant"]


# --- T021: deterministic confirmation state machine (research D2/D3/D6) --------------


def _script_turn(monkeypatch, steps):
    """Script sequential model steps for one send_message turn."""
    state = {"i": 0}

    async def fake_chat(messages, tools):
        i = min(state["i"], len(steps) - 1)
        state["i"] += 1
        step = steps[i]
        if "tool_call" in step:
            from types import SimpleNamespace

            return SimpleNamespace(
                content=None,
                tool_calls=[
                    SimpleNamespace(
                        call_id=f"call_{i}",
                        name=step["tool_call"]["name"],
                        arguments=json.dumps(step["tool_call"]["arguments"]),
                    )
                ],
            )
        from types import SimpleNamespace

        return SimpleNamespace(content=step["reply"], tool_calls=[])

    monkeypatch.setattr(assistant_service, "_chat", fake_chat)


def _enable(monkeypatch):
    settings = SimpleNamespace(openai_api_key="sk-test")
    monkeypatch.setattr(assistant_service, "get_settings", lambda: settings)


async def _draft_ticket(db, monkeypatch, user, **overrides) -> None:
    """Drive a propose_ticket draft through a real turn."""
    from sqlalchemy import select

    from app.models.category import Category

    category = (
        await db.execute(select(Category).where(Category.name == "Cat"))
    ).scalar_one_or_none()
    if category is None:
        category = Category(name="Cat", needs_approval=False, is_active=True)
        db.add(category)
        await db.flush()

    payload = {
        "description": "Draft description",
        "category_id": category.id,
        "priority": "medium",
    }
    payload.update(overrides)
    _script_turn(
        monkeypatch,
        [
            {"tool_call": {"name": "propose_ticket", "arguments": payload}},
            {"reply": "Here is the draft — shall I create it?"},
        ],
    )
    turn = await assistant_service.send_message(db, user, "create a ticket")
    assert turn.pending_action is not None


_AFFIRMATIVES = ["yes", "confirm", "proceed", "go ahead", "looks good", "create it", "post it"]


@pytest.mark.parametrize("word", _AFFIRMATIVES)
async def test_affirmative_immediate_reply_confirms_and_creates(
    db, monkeypatch, word
) -> None:
    user = await make_user(db, email=f"confirm.{word.replace(' ', '')}@example.com")
    _enable(monkeypatch)
    await _draft_ticket(db, monkeypatch, user)

    turn = await assistant_service.send_message(db, user, word)

    assert turn.pending_action is None
    assert "created" in turn.assistant_message.content.lower()
    # The ticket exists through the service path (audit identical, FR-004).
    from app.models.ticket import Ticket

    tickets = (await db.execute(select(Ticket))).scalars().all()
    assert len(tickets) == 1


async def test_unrelated_message_voids_pending(db, monkeypatch) -> None:
    user = await make_user(db, email="void1@example.com")
    _enable(monkeypatch)
    await _draft_ticket(db, monkeypatch, user)

    _script_turn(monkeypatch, [{"reply": "Sure — what would you like to know?"}])
    await assistant_service.send_message(db, user, "what is ticket 5?")

    assert await assistant_service.get_pending_action(db, user) is None


async def test_stale_yes_after_void_confirms_nothing(db, monkeypatch) -> None:
    user = await make_user(db, email="void2@example.com")
    _enable(monkeypatch)
    await _draft_ticket(db, monkeypatch, user)

    _script_turn(monkeypatch, [{"reply": "cancelled — ask again anytime"}])
    await assistant_service.send_message(db, user, "actually, cancel that")
    assert await assistant_service.get_pending_action(db, user) is None

    _script_turn(monkeypatch, [{"reply": "There is nothing pending."}])
    turn = await assistant_service.send_message(db, user, "yes")

    # Nothing was executed; the yes was treated as an ordinary message.
    from app.models.ticket import Ticket

    tickets = (await db.execute(select(Ticket))).scalars().all()
    assert tickets == []
    assert turn.pending_action is None


async def test_new_draft_supersedes_old_pending(db, monkeypatch) -> None:
    user = await make_user(db, email="supersede@example.com")
    _enable(monkeypatch)
    await _draft_ticket(db, monkeypatch, user)
    first = await assistant_service.get_pending_action(db, user)

    await _draft_ticket(db, monkeypatch, user, description="Updated draft")
    second = await assistant_service.get_pending_action(db, user)

    assert second is not None and second.id != first.id
    assert second.payload["description"] == "Updated draft"


async def test_no_model_tool_can_execute_a_write() -> None:
    """Research D2: the registry contains read + draft tools only — the
    model has no path to execute a mutation (FR-013a/FR-014)."""
    names = {d["function"]["name"] for d in assistant_tools.TOOL_DEFINITIONS}
    assert "propose_ticket" in names
    forbidden = {
        "create_ticket", "post_comment", "execute_pending_action",
        "change_status", "assign_ticket", "approve_ticket", "mark_read",
    }
    assert names.isdisjoint(forbidden)


async def test_draft_tool_creates_pending_not_a_ticket(db, monkeypatch) -> None:
    user = await make_user(db, email="draftonly@example.com")
    _enable(monkeypatch)
    await _draft_ticket(db, monkeypatch, user)

    from app.models.ticket import Ticket

    tickets = (await db.execute(select(Ticket))).scalars().all()
    assert tickets == []
    pending = await assistant_service.get_pending_action(db, user)
    assert pending is not None
    assert pending.status == assistant_service.AssistantActionStatus.pending


# --- feature 014 T007: deterministic cancellation (research D4) -----------------------


_CANCELLATIONS = ["cancel", "no", "don't", "discard", "never mind", "forget it"]


@pytest.mark.parametrize("word", _CANCELLATIONS)
async def test_cancellation_voids_pending_without_model_call(
    db, monkeypatch, word
) -> None:
    """One-click Cancel (and typed equivalents) must void the pending draft
    deterministically — the model is never invoked and the reply is honest."""
    user = await make_user(
        db, email=f"cancel.{word.replace(' ', '').replace(chr(39), '')}@example.com"
    )
    _enable(monkeypatch)
    await _draft_ticket(db, monkeypatch, user)
    calls = _patch_chat(monkeypatch, replies=["should never be used"])

    turn = await assistant_service.send_message(db, user, word)

    assert turn.pending_action is None
    assert await assistant_service.get_pending_action(db, user) is None
    assert calls == []  # deterministic path — zero model invocations
    lowered = turn.assistant_message.content.lower()
    assert "drop" in lowered or "cancel" in lowered


async def test_cancel_sentence_with_more_words_is_not_cancellation(
    db, monkeypatch
) -> None:
    """Exact-match, fail-safe: anything beyond the bare words is NOT a
    deterministic cancellation — it voids the pending action (existing
    rule) and runs a normal model turn."""
    user = await make_user(db, email="cancel.edge@example.com")
    _enable(monkeypatch)
    await _draft_ticket(db, monkeypatch, user)
    _script_turn(monkeypatch, [{"reply": "Got it — let me know what you need."}])

    turn = await assistant_service.send_message(
        db, user, "cancel that idea, actually proceed"
    )

    assert await assistant_service.get_pending_action(db, user) is None
    assert turn.assistant_message.content == "Got it — let me know what you need."


async def test_affirmative_still_takes_priority_over_cancellation(
    db, monkeypatch
) -> None:
    """'confirm' is affirmative; even though 'no' is a cancellation, the
    confirmed execution path is untouched (FR-011 regression)."""
    user = await make_user(db, email="cancel.prio@example.com")
    _enable(monkeypatch)
    await _draft_ticket(db, monkeypatch, user)

    turn = await assistant_service.send_message(db, user, "confirm")

    assert "created" in turn.assistant_message.content.lower()
    assert await assistant_service.get_pending_action(db, user) is None


def test_propose_comment_guides_context_resolution() -> None:
    tool = next(
        d
        for d in assistant_tools.TOOL_DEFINITIONS
        if d["function"]["name"] == "propose_comment"
    )
    lowered = tool["function"]["description"].lower()
    assert "conversation" in lowered  # resolve target from context
    assert "one" in lowered and "question" in lowered  # single disambiguation


def test_system_prompt_declares_context_resolution_rules() -> None:
    prompt = assistant_service._SYSTEM_PROMPT.lower()
    assert "that ticket" in prompt or "vague" in prompt
    assert "one question" in prompt
