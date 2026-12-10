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
