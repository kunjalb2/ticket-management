"""Pydantic v2 schemas for AI triage suggestions (feature 015,
contracts/triage-api.md).

Two layers share this module:
- `TriageSuggestionDraft` — the adapter's structured-output contract with
  the model (raw strings; matched/validated server-side in triage_service).
- The API request/response models — typed outcome union that is always
  HTTP 200 for AI-side failures (FR-007); only input-shape problems (401
  unauthenticated / 422 malformed body) are HTTP errors (research D2).
"""

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.models.ticket import TicketPriority


class TriageSuggestionDraft(BaseModel):
    """The model's raw structured output (research D4) — every part
    independently optional (FR-002); validation against real categories /
    the priority enum happens in triage_service, never here."""

    category: str | None = None
    priority: str | None = None
    summary: str | None = Field(default=None, max_length=300)
    rationale: str | None = Field(default=None, max_length=500)


class TriageSuggestionRequest(BaseModel):
    """Body of `POST /api/tickets/triage-suggestion` — the description is
    the system's sole free-text field (research D1)."""

    description: str = Field(min_length=1, max_length=2000)

    @field_validator("description")
    @classmethod
    def _trim_description(cls, value: str) -> str:
        trimmed = value.strip()
        if not trimmed:
            raise ValueError("description must not be blank")
        return trimmed


TriageNoSuggestionReason = Literal[
    "misconfigured",
    "unavailable",
    "timeout",
    "invalid_response",
    "no_matching_category",
    "insufficient_input",
]


class TriageCategoryRef(BaseModel):
    """A category resolved server-side against ACTIVE categories — the
    strip never renders an invented name (FR-003)."""

    id: int
    name: str


class TriageSuggestionResult(BaseModel):
    """Typed outcome of one suggestion request (contracts/triage-api.md §1)
    — always 200; AI failures carry `status="no_suggestion"` + a
    machine-readable reason instead of an HTTP error (FR-007)."""

    status: Literal["suggestion", "no_suggestion"]
    # suggestion case (each part independently optional, FR-002):
    category: TriageCategoryRef | None = None
    priority: TicketPriority | None = None
    summary: str | None = None
    rationale: str | None = None
    # no-suggestion case:
    reason: TriageNoSuggestionReason | None = None


class TriageSuggestionContext(BaseModel):
    """Client-echoed audit context on `POST /api/tickets` (contracts
    §2, research D5) — present only when a suggestion strip was displayed
    for that form session. Same trust model as feature-009's
    `source: "board"`; final values are read from the created ticket."""

    applied: bool
    category_id: int | None = None
    category_name: str | None = None
    priority: TicketPriority | None = None
    summary: str | None = Field(default=None, max_length=300)
    rationale: str | None = Field(default=None, max_length=500)


class TriageCategoryOverride(BaseModel):
    """One suggested→final category override pair (contracts §3) — the
    taxonomy-gap signal (SC-005). `from_category_name` is the snapshot from
    the outcome row (stable across renames); `to_category_name` is live."""

    from_category_id: int
    from_category_name: str | None
    to_category_id: int
    to_category_name: str
    count: int


class TriageInsights(BaseModel):
    """Leader-scoped suggestion accuracy (contracts §3, research D8) —
    derived entirely from the immutable outcome rows."""

    total: int
    applied: int
    overridden: int
    unused: int
    category_overrides: list[TriageCategoryOverride]
