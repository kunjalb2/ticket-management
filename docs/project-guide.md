# Ticket Management System — Project Guide

**What this project is, how to run it, and how to learn it — written for someone
new to Python.**

> Pair this with [`spec-driven-development-guide.md`](./spec-driven-development-guide.md),
> which explains *how* this project was built (the Spec-Driven Development process).
> This document explains *what* was built and *how to learn from it*.

---

## Table of Contents

1. [What is this project?](#1-what-is-this-project)
2. [The big picture: architecture diagram](#2-the-big-picture-architecture-diagram)
3. [Features, explained](#3-features-explained)
4. [The tech stack (and why each piece exists)](#4-the-tech-stack-and-why-each-piece-exists)
5. [Setup from zero (Windows, step by step)](#5-setup-from-zero-windows-step-by-step)
6. [Using the application](#6-using-the-application)
7. [Understanding the backend — a guided code tour](#7-understanding-the-backend--a-guided-code-tour)
8. [Understanding the frontend — a guided code tour](#8-understanding-the-frontend--a-guided-code-tour)
9. [The database model](#9-the-database-model)
10. [The ticket lifecycle state machine](#10-the-ticket-lifecycle-state-machine)
11. [Testing: what exists and how to read it](#11-testing-what-exists-and-how-to-read-it)
12. [Python concepts you'll meet, in learning order](#12-python-concepts-youll-meet-in-learning-order)
13. [Suggested 2-week learning path through this codebase](#13-suggested-2-week-learning-path-through-this-codebase)
14. [Troubleshooting](#14-troubleshooting)
15. [Where to look things up](#15-where-to-look-things-up)

---

## 1. What is this project?

A **full-stack Ticket Management System** — the kind of system a company's internal
support desk would use. Team members raise tickets (issues, requests, problems),
team leaders approve and route them, and support members fix them. Every step is
recorded in an audit history, and an AI can recommend the best person to handle
each ticket.

It was built feature-by-feature using **Spec-Driven Development** — every feature
in `specs/NNN-name/` has a full specification, plan, and test-first task list
written *before* the code.

### Who uses it? Four roles

| Role | What they do in the system |
|---|---|
| **Super Admin** | Sets everything up: creates teams, manages users, assigns team leaders, reassigns tickets, sees the org-wide dashboard |
| **Team Leader** | Approves or rejects tickets raised by their team that need approval, sees the team's pending-approval queue and status overview |
| **Support Team Member** | Gets tickets assigned to them (by a leader or by the AI), works them through the status flow, maintains their skill profile |
| **Team Member** (any user) | Raises tickets, tracks their own tickets' status |

### The feature list

| # | Feature | In one sentence |
|---|---|---|
| 001 | User & Team Management | Teams, users, roles, multi-leader teams, roster, skill profiles, login with lockout |
| 002 | Issue Category Management | Ticket categories with an "active" flag and a "Needs Approval" flag |
| 003 | Ticket Lifecycle | Create tickets, approval workflow, manual assignment, a strict status state machine, immutable history |
| 004 | AI Ticket Assignment | OpenAI recommends the best support member for a ticket; humans can override; failures degrade gracefully |
| 005 | Dashboards & Reporting | Role-specific dashboards + a shared, heavily filterable ticket list |
| 006 | Frontend UI Modernization | URL-routed refresh-safe pages, modals, design system, charts, toasts, accessibility |
| 007 | Skill Profile Management | Skill tags + bio per user, self/leader/admin managed, feeding AI assignment; user audit history |
| 008 | Comments, Q&A & Notifications | Immutable ticket comment threads with question flags, computed awaiting-response, participant notifications |
| 009 | Ticket Kanban Board | Drag-and-drop board for Support members' assigned tickets; read-only journey board for creators; drags reuse the status action |

---

## 2. The big picture: architecture diagram

### 2.1 System overview

```mermaid
flowchart LR
    subgraph Browser["🖥️ Browser — http://localhost:5173"]
        UI["React 18 + TypeScript (strict)<br/>Vite dev server · Tailwind CSS<br/>React Router · TanStack Query"]
    end

    subgraph Backend["⚙️ Backend — http://localhost:8000"]
        direction TB
        API["FastAPI (async)<br/>app/api/*.py<br/>thin routers"]
        AUTH["core/dependencies.py<br/>get_current_user · require_role<br/>(single auth enforcement point)"]
        SVC["app/services/*.py<br/>ALL business rules live here"]
        SCHEMA["app/schemas/*.py<br/>Pydantic v2 request/response models<br/>→ define the OpenAPI contract"]
        MODELS["app/models/*.py<br/>SQLAlchemy 2.0 typed models"]
        BG["Background task<br/>(AI assignment,<br/>post create/approve)"]
    end

    DB[("🗄️ MySQL 8<br/>localhost:3306<br/>schema via Alembic")]
    OPENAI["☁️ OpenAI API<br/>(optional; failures →<br/>ai_fallback history entry)"]

    UI -->|"HTTP + tm_session cookie<br/>/api proxied by Vite"| API
    API --> AUTH --> SVC
    SVC --> MODELS --> DB
    API --> SCHEMA
    SVC --> BG --> OPENAI
    BG --> SVC

    API -.->|"/openapi.json"| GEN["npm run generate-api<br/>→ src/api/schema.d.ts<br/>(single source of types)"]
    GEN -.-> UI

    style UI fill:#dbeafe,stroke:#2563eb
    style SVC fill:#fef9c3,stroke:#ca8a04
    style DB fill:#dcfce7,stroke:#16a34a
    style OPENAI fill:#f3e8ff,stroke:#9333ea
```

### 2.2 The life of a request (read this twice — it explains the whole backend)

Every API call follows exactly one path. Here is a Team Leader approving a ticket:

```mermaid
sequenceDiagram
    participant B as Browser (React)
    participant V as Vite proxy (:5173 → /api → :8000)
    participant R as api/tickets.py (router)
    participant D as core/dependencies.py
    participant S as services/ticket_service.py
    participant SM as services/ticket_state_machine.py
    participant DB as MySQL (async session)

    B->>V: POST /api/tickets/42/approve (cookie: tm_session)
    V->>R: forwards request
    R->>D: Depends(get_current_user)
    D->>DB: look up session token, check expiry + user active
    D-->>R: current_user (or 401)
    R->>D: role check via require_role("Team Leader", "Super Admin")
    D-->>R: allowed (or 403)
    R->>S: approve_ticket(ticket_id=42, actor=current_user)
    S->>SM: assert_transition(PENDING_APPROVAL → OPEN)
    SM-->>S: valid ✅
    S->>DB: BEGIN (row-locked) → update status → insert ticket_history row → COMMIT
    S-->>R: TicketResponse (Pydantic model)
    R-->>B: 200 OK + JSON
    B->>B: TanStack Query invalidates cache → UI refetches
```

The layering rule (Constitution VI): **routers stay thin** (wiring only),
**services hold every business rule**, **schemas define the contract**,
**models persist data**. If you're looking for where a rule lives — "can this
person approve?" — it is always in `services/`, never in `api/`.

---

## 3. Features, explained

### 001 — User & Team Management
- **Teams** (PHP, Java, QA, Support…) created/edited/deactivated by the Super Admin.
  A team can have **any number of leaders**, and one person can lead several teams
  (a many-to-many `team_leaders` table — clarified in the spec before coding).
- **Users** have one of three roles. Deactivating users preserves history.
- **Login** uses a `tm_session` cookie: the server stores only a *hash* of the
  session token, sessions expire (`SESSION_TTL_DAYS`), and repeated failed
  logins lock the account (`LOCKOUT_THRESHOLD` within `LOCKOUT_WINDOW_MINUTES`).
- **Skill profiles**: support members describe their skills/bio — this feeds the AI in 004.

### 002 — Issue Category Management
Categories (e.g., "Network Issue", "Bug Report") with two flags:
- **Active** — inactive categories can't be picked for new tickets.
- **Needs Approval** — tickets in these categories start as `PENDING_APPROVAL`
  instead of `OPEN`. This one flag drives the entire approval workflow in 003.

### 003 — Ticket Lifecycle
The core: creation (category + description + priority Low/Medium/High/Critical),
immutable history log of every change, leader approve/reject, manual assignment
and reassignment, and a strict status machine (see [Section 10](#10-the-ticket-lifecycle-state-machine)).

### 004 — AI Ticket Assignment
When a ticket reaches the assignment stage, a **background task** sends the
category, description, and all support members' skill profiles to OpenAI and gets
back a ranked recommendation (top candidate + confidence + reasoning). It
auto-assigns the top pick, records the reasoning in history, and — critically —
**every failure degrades to an `ai_fallback` history entry**; the ticket is never
blocked, and humans can always override (the override and the original
recommendation are both stored, per Constitution VII).

### 005 — Dashboards, Ticket Listing & Reporting
Each role gets a dashboard scoped to what they may see (Super Admin: org-wide
stats; Team Leader: their team's queue; Member: their tickets). One shared ticket
list with combinable filters (status, priority, category, assignee, team, date
range, search) and sorting.

### 006 — Frontend UI Modernization
Presentation-only rework: every view has its **own URL** (refresh-safe,
shareable — Constitution VIII), create/edit happens in **modals or dedicated
routes** (Constitution IX), consistent Tailwind design system, dashboard charts,
toasts, accessibility.

### 007 — Skill Profile Management
Completes 001's never-built skill/bio scope: per-user free-text skill tags
(optional proficiency) + bio (`skill_profiles`), editable by the user
themselves, the Super Admin, or a Team Leader of their team — everyone else is
denied, even for reads. Feeds 004's AI matching. Also adds an immutable
`user_history` audit table.

### 008 — Ticket Comments, Q&A & Notifications
An immutable chronological comment thread on every ticket, with an optional
`is_question` flag. The ticket's `awaiting_response` state is **computed,
never stored** (only the respondent's later comment clears it). Posting a
comment writes the comment, a `commented` history entry, and notification rows
in one transaction. Participants (creator ↔ assignee) get notifications with
an unread count; comments have no edit/delete — audit integrity.

### 009 — Ticket Kanban Board
A routed `/tickets/board` Kanban view. Support-team members get a
**drag-and-drop board** of tickets assigned to them (Open / In Progress /
On Hold / Done); every other member gets a **read-only board** of tickets they
raised across all six statuses. There is no board endpoint and no second
mutation path: every drag calls the existing status action with an optional
`source: "board"` field (recorded in history `detail`), optimistic move with
revert-on-failure, `@dnd-kit/core` with keyboard support. Status changes now
also notify the other ticket participant — identically for manual and board
changes — via a new `status_changed` notification type (migration `0007`).

---

## 4. The tech stack (and why each piece exists)

### Backend (`backend/`) — Python 3.12+

| Technology | What it is | Why it's here |
|---|---|---|
| **FastAPI** | Modern async web framework | Auto-generates the `/openapi.json` contract; async by default (Constitution V) |
| **Pydantic v2** | Data validation via type hints | Every request/response is a typed model; invalid data is rejected at the edge |
| **SQLAlchemy 2.0** (async) | ORM | Typed mapped columns; async DB access |
| **MySQL 8** | Relational database | Stores everything |
| **Alembic** | Migration tool | All schema changes are versioned, reviewable, reversible (Constitution V) |
| **pytest + pytest-asyncio** | Testing | Unit tests for services, integration tests for every endpoint |
| **mypy (strict)** | Type checker | Catches type bugs before runtime (Constitution II) |

### Frontend (`frontend/`) — Node 20+

| Technology | What it is | Why it's here |
|---|---|---|
| **React 18 + TypeScript (strict)** | UI framework | Component model + compile-time type safety |
| **Vite** | Dev server & bundler | Fast HMR; proxies `/api` → :8000 so there's no CORS setup |
| **Tailwind CSS** | Utility-first styling | The design system (006) |
| **React Router** | URL routing | Every view has its own URL (Constitution VIII) |
| **TanStack Query** | Server-state management | Caching, refetching, invalidation — no manual `useEffect` fetch loops |
| **openapi-fetch + generated `schema.d.ts`** | Typed API client | Frontend types are *generated from the backend contract* — they can't drift (Constitution IV) |

### The single most important workflow rule

```text
Changed any backend endpoint?
  1. restart the backend (so /openapi.json updates)
  2. cd frontend && npm run generate-api
→ frontend types now match the backend exactly.
Never hand-edit src/api/schema.d.ts. Never hand-write types that exist there.
```

---

## 5. Setup from zero (Windows, step by step)

### Prerequisites

1. **Python 3.12+** — check with `python --version`
2. **Node 20+** — check with `node --version`
3. **MySQL 8** running locally on `localhost:3306` with user `root` and no password
   (the defaults the tests and app expect)

### Step 1 — Database + backend

```bash
cd backend
python -m venv .venv                      # create an isolated Python environment
.venv/Scripts/pip install -e .            # install the app + deps into it
.venv/Scripts/alembic upgrade head        # create all DB tables via migrations

# Bootstrap the very first Super Admin (refuses if one already exists):
set INITIAL_ADMIN_NAME=System Admin
set INITIAL_ADMIN_EMAIL=admin@ticket.local
set INITIAL_ADMIN_PASSWORD=change-me-please
.venv/Scripts/python scripts/create_initial_admin.py

# Start the API server:
.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000
```

> On Linux/macOS the venv paths are `.venv/bin/…` instead of `.venv/Scripts/…`.

Verify: open **http://localhost:8000/docs** — you should see the interactive
Swagger UI listing every endpoint. This is also where the OpenAPI contract
lives (`/openapi.json`).

### Step 2 — Frontend

```bash
cd frontend
npm install
npm run generate-api    # generate typed API client from backend /openapi.json
npm run dev             # → http://localhost:5173
```

Open **http://localhost:5173**, log in with the admin credentials above, and you're in.

### Configuration (all env-driven, no secrets in code)

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | MySQL connection string |
| `SESSION_TTL_DAYS` | How long a login session lasts |
| `LOCKOUT_THRESHOLD` / `LOCKOUT_WINDOW_MINUTES` | Failed-login lockout policy |
| `COOKIE_SECURE` | Set `true` when serving over TLS |
| `OPENAI_API_KEY` | Enables AI assignment (feature 004 degrades gracefully without it) |
| `TEST_DATABASE_URL` | Database used by the integration test rig |

---

## 6. Using the application

A realistic first session:

1. **Log in** as the Super Admin (`admin@ticket.local`).
2. **Create teams** — e.g., "PHP", "QA", "Support" (Teams → New).
3. **Create users** with appropriate roles; assign Team Leaders to teams
   (a person can lead multiple teams).
4. **Give support members skill profiles** (Roster / Skill Profile) — write real
   skill descriptions; this is what the AI reads in step 7.
5. **Create categories** — mark "Bug Report" as *Needs Approval*, "How-to" as not.
6. **Log in as a Team Member** and raise two tickets: one in each category.
   Watch: the "Bug Report" ticket lands in `PENDING_APPROVAL`; the other is `OPEN`.
7. **Log in as the Team Leader** → Approvals queue → approve the pending ticket.
   If `OPENAI_API_KEY` is set, the ticket then gets auto-assigned to the best-matched
   support member, with the AI's reasoning visible in the ticket history.
8. **Work the ticket**: `OPEN → IN_PROGRESS → ON_HOLD → DONE` (see Section 10).
9. **Check the dashboards** as each role — each one sees only its permitted slice.

For an automated end-to-end check of the same flows:
`scripts/e2e_validate.py` (needs the backend on :8000 and the bootstrapped admin).

---

## 7. Understanding the backend — a guided code tour

Read these files **in this order**. Each one is small and teaches one concept.

### 7.1 `backend/app/main.py` — the entry point
FastAPI app creation, router registration, startup. Start here to see how the
pieces plug together.

### 7.2 `backend/app/core/config.py` — typed settings
Pydantic Settings reading environment variables. Notice: **no config is
hard-coded anywhere else**; everything env-driven.

### 7.3 `backend/app/models/user.py` — a typed SQLAlchemy model
Your first look at ORM models: a table class with typed mapped columns.

### 7.4 `backend/app/schemas/user.py` — request/response models
Pydantic models. Observe the pattern: separate `Create`/`Update`/`Response`
models. These define what the API accepts and returns — and therefore the
OpenAPI contract.

### 7.5 `backend/app/core/dependencies.py` — THE auth gate
Two functions to study closely:
- `get_current_user` — reads the `tm_session` cookie, looks up the hashed token,
  checks expiry and inactive-user cutoff.
- `require_role(*roles)` — the 403 gate. **Routers never check roles inline**;
  they declare `Depends(require_role("Super Admin"))`. Auth is enforced in
  exactly one place in the whole codebase.

### 7.6 `backend/app/services/user_service.py` — business rules
The heart of the architecture. All rules live here (uniqueness checks,
deactivation guards, etc.), fully unit-testable without HTTP.

### 7.7 `backend/app/api/users.py` — a thin router
Compare with the service: the router does *only* dependency wiring and status
codes. No `if` business logic. This contrast (7.6 vs 7.7) is the layering lesson.

### 7.8 `backend/app/services/ticket_state_machine.py` — transitions as data
The status transition table is a plain dict (`TRANSITIONS`), not scattered
`if` statements. `ticket_service` calls `assert_transition` inside every locked
transaction. Adding a new transition = adding a table row, not new branches.

### 7.9 `backend/app/services/ai_assignment_service.py` + `openai_client_adapter.py`
Feature 004. Notice the **adapter pattern** (typed Pydantic output from OpenAI),
the **module-level `_factory` seam** (tests rebind it), and the **total failure
containment** — no exception escapes `run_for_ticket`; everything degrades to
an `ai_fallback` history entry.

### 7.10 `backend/alembic/versions/` — the migration history
The entire schema evolution, in order, each reversible (upgrade + downgrade).

---

## 8. Understanding the frontend — a guided code tour

### 8.1 `frontend/src/api/client.ts` + `src/api/schema.d.ts`
The contract. `client.ts` creates the `openapi-fetch` client and derives **all**
domain types from the generated schema. This is why frontend/backend types can
never disagree.

### 8.2 `frontend/src/auth/AuthContext.tsx`
Login state: holds the current user, exposes login/logout; the session cookie
does the actual auth on every request.

### 8.3 `frontend/src/features/<domain>/`
One folder per domain (`teams`, `users`, `roster`, `categories`, `skill-profile`,
`tickets`, `dashboard`), each containing:
- **pages** — routed views (each primary view has its own URL — Constitution VIII)
- **hooks** — TanStack Query hooks (`useTeams()`, `useCreateTeam()`, …) wrapping
  the typed client
- **`*.test.tsx`** — co-located component tests

### 8.4 One feature folder, end to end
Read `features/teams/` fully: the hook → the page → the modal (create/edit never
inline in lists — Constitution IX) → the test. This folder is the template for
every other domain.

---

## 9. The database model

```mermaid
erDiagram
    users ||--o{ user_teams : "member of"
    teams ||--o{ user_teams : "has members"
    users ||--o{ team_leaders : "leads"
    teams ||--o{ team_leaders : "led by"
    users ||--o{ skill_profiles : "has"
    users ||--o{ sessions : "authenticated by"
    users ||--o{ tickets : "creates"
    users ||--o{ tickets : "assigned to"
    categories ||--o{ tickets : "classifies"
    tickets ||--o{ ticket_history : "records"

    users {
        int id PK
        string name
        string email UK "unique"
        enum role "Super Admin | Team Leader | Team Member"
        bool is_active
        datetime created_at
    }
    teams {
        int id PK
        string name UK "unique"
        string description
        bool is_active
    }
    team_leaders {
        int team_id FK
        int user_id FK "many-to-many: a user can lead many teams"
    }
    user_teams {
        int team_id FK
        int user_id FK "roster membership"
    }
    skill_profiles {
        int user_id FK
        text skills
        text bio
    }
    sessions {
        int id PK
        int user_id FK
        string token_hash "hashed — never the raw token"
        datetime expires_at
    }
    categories {
        int id PK
        string name UK
        bool is_active
        bool needs_approval "drives PENDING_APPROVAL"
    }
    tickets {
        int id PK
        int category_id FK
        int created_by FK
        int assigned_to FK "nullable"
        text description
        enum priority "Low | Medium | High | Critical"
        enum status "see state machine"
        datetime created_at
        datetime updated_at
    }
    ticket_history {
        int id PK
        int ticket_id FK
        int actor_id FK
        string action "created · approved · rejected · assigned · ai_fallback · override …"
        string from_status
        string to_status
        json detail "e.g. original AI recommendation on override"
        datetime created_at "immutable log — never updated"
    }
```

Schema changes go through **Alembic only** — the history in
`backend/alembic/versions/` *is* the schema's biography.

---

## 10. The ticket lifecycle state machine

The heart of feature 003, implemented as data in
`backend/app/services/ticket_state_machine.py`:

```mermaid
stateDiagram-v2
    [*] --> OPEN : created (category.needs_approval = false)
    [*] --> PENDING_APPROVAL : created (category.needs_approval = true)

    PENDING_APPROVAL --> OPEN : Team Leader approves
    PENDING_APPROVAL --> REJECTED : Team Leader rejects

    OPEN --> IN_PROGRESS : assignee starts work<br/>(assigned by leader/admin, or AI)
    OPEN --> ON_HOLD
    IN_PROGRESS --> ON_HOLD
    ON_HOLD --> IN_PROGRESS
    ON_HOLD --> OPEN
    IN_PROGRESS --> DONE : work complete

    REJECTED --> [*]
    DONE --> [*]

    note right of PENDING_APPROVAL
        Team Leader / Super Admin decide
    end note
    note right of DONE
        Terminal status
    end note
    note left of REJECTED
        Terminal status
    end note
```

Rules enforced by the code:
- **`done` and `rejected` are terminal** — no transitions out.
- **Every transition is validated** by `assert_transition` inside a locked DB
  transaction — an invalid transition is impossible, not just discouraged.
- **Every change writes an immutable `ticket_history` row** — the audit log is
  append-only; nothing ever updates or deletes it.
- **AI assignment happens after create/approve** as a background task; it can
  auto-assign, but humans can always reassign, and both the recommendation and
  the override land in history.

---

## 11. Testing: what exists and how to read it

The constitution makes test-first non-negotiable, so the tests are extensive
and organized to mirror the source:

```text
backend/tests/
├── unit/          ← service-layer business rules (fast, no HTTP)
│   └── test_user_service.py, test_ticket_service.py, …
└── integration/   ← every endpoint via httpx ASGITransport (full app, real MySQL)
    └── test_teams_api.py, test_tickets_api.py, …

frontend/src/      ← co-located component tests (*.test.tsx, vitest)
```

Commands:

```bash
# one test file
cd backend && .venv/Scripts/python -m pytest tests/unit/test_user_service.py
# one single test
cd backend && .venv/Scripts/python -m pytest tests/unit/test_user_service.py::test_name
# all backend tests (integration tests auto-create/drop the ticket_management_test DB)
cd backend && .venv/Scripts/python -m pytest
# type gates
cd backend && .venv/Scripts/python -m mypy app mcp_server
cd frontend && npx tsc --noEmit
# component tests
cd frontend && npm run test
```

**How to read an integration test** (this is the SDD payoff): open
`backend/tests/integration/test_teams_api.py`. Each test is basically one
acceptance scenario from `specs/001-user-team-management/spec.md` turned into
code — Given (seed data) / When (HTTP call) / Then (assert status + body).
The spec → test traceability is direct.

Every endpoint has at least: **happy path + one error path + a role sweep**
(which roles get 200 vs 403). AI features additionally prove the override is
auditable (Constitution VII).

---

## 12. Python concepts you'll meet, in learning order

You said you're new to Python. Here are the concepts this codebase uses, ordered
by where you'll first hit them — learn each one when you reach it:

| Order | Concept | First seen in | Plain-English explanation |
|---|---|---|---|
| 1 | **Virtual environments** (`.venv/`) | setup | A private folder of Python packages for this project only — avoids version conflicts between projects |
| 2 | **Type hints** (`def f(x: int) -> str`) | everywhere | Optional annotations saying what types functions take/return. Python doesn't enforce them at runtime; **mypy** does it before runtime |
| 3 | **Decorators** (`@app.get`, `@router.post`) | `api/*.py` | `@thing` wraps a function to add behavior — here it registers the function as an HTTP handler |
| 4 | **`async` / `await`** | everywhere | Cooperative multitasking: while waiting on the DB or network, the server handles other requests instead of blocking |
| 5 | **Pydantic models** (BaseModel) | `schemas/` | Classes that validate data: `email: EmailStr` rejects a bad email automatically, returning a clean 422 |
| 6 | **Dependency injection** (`Depends(...)`) | `api/`, `core/dependencies.py` | You declare *"this handler needs the current user"*; FastAPI builds it before calling your code |
| 7 | **SQLAlchemy 2.0 models & async sessions** | `models/`, services | Python classes mapped to DB tables; the session tracks changes and commits them as a transaction |
| 8 | **Alembic migrations** | `alembic/versions/` | Versioned, reversible scripts that change the DB schema |
| 9 | **`Enum`s** | `models/ticket.py` | A type with a fixed set of values (`Priority.LOW … CRITICAL`) — invalid values can't exist |
| 10 | **context managers** (`async with session.begin():`) | services | Guarantees cleanup/commit-or-rollback even if an error occurs mid-block |
| 11 | **the Adapter pattern / seams** | `openai_client_adapter.py`, `_factory` | A small wrapper isolating an external system (OpenAI) so tests can substitute it |
| 12 | **fixtures** (pytest) | `tests/` | Reusable test setup (a fresh DB, a logged-in client) injected into tests by name |

---

## 13. Suggested 2-week learning path through this codebase

### Week 1 — Backend & Python fundamentals

| Day | Do this |
|---|---|
| **1** | Get it running (Section 5). Click around the UI. Browse `/docs` (Swagger UI) and try `GET /users` from the browser. |
| **2** | Python basics + type hints. Then read `app/models/user.py` and `app/schemas/user.py` side by side (Section 12 items 1–5). |
| **3** | Read `app/core/dependencies.py` until `get_current_user` and `require_role` make sense. Trace one 403 in the Swagger UI. |
| **4** | Read `services/user_service.py` + its unit test `tests/unit/test_user_service.py` together — rule by rule, test by test. |
| **5** | Read `api/users.py` and notice how *thin* it is compared to the service. Then read an integration test and see the same endpoints from the outside. |
| **6–7** | Ticket domain: `ticket_state_machine.py` → `services/ticket_service.py` → `api/tickets.py`. Draw the state machine from the `TRANSITIONS` dict by hand and compare with Section 10. |

### Week 2 — Frontend, AI, and the SDD artifacts

| Day | Do this |
|---|---|
| **8** | TypeScript strict mode + `api/client.ts`. Change one endpoint response field in the backend, restart, `npm run generate-api`, and watch the type error appear. (Revert after.) |
| **9** | `auth/AuthContext.tsx` + one feature folder completely (`features/teams/`): hook → page → modal → test. |
| **10** | The AI feature: `ai_assignment_service.py` → `openai_client_adapter.py` → the `_factory` seam and the fallback tests. Try it with no `OPENAI_API_KEY` set and watch the `ai_fallback` history entry appear. |
| **11** | Alembic: `alembic history`, read one migration file up *and* down. |
| **12** | Read `specs/003-ticket-lifecycle/spec.md`, then its `tasks.md`, then the tests it produced. This is where SDD clicks. |
| **13** | Read the constitution and audit one small feature against it — can you find where each quality gate was satisfied? |
| **14** | Practice: add a trivial field (e.g., `description` on a user) end-to-end through the full SDD + code + test + generate-api cycle. If you can do this, you've learned the whole system. |

---

## 14. Troubleshooting

| Symptom | Likely cause / fix |
|---|---|
| `alembic upgrade head` fails | MySQL not running, or `DATABASE_URL` wrong. Confirm MySQL 8 on `localhost:3306` as `root` with no password |
| Tests fail with DB errors | Integration tests create/drop `ticket_management_test` — make sure `root` has rights and no other test run is holding it |
| Frontend types don't match the API | Backend changed but wasn't restarted, or you forgot `npm run generate-api` |
| Login always fails after restart? Check lockout | Too many bad attempts lock the account (`LOCKOUT_THRESHOLD` within `LOCKOUT_WINDOW_MINUTES`) — wait for the window or check `sessions` rows |
| AI never assigns tickets | Expected without `OPENAI_API_KEY` — the system deliberately degrades to the manual flow with an `ai_fallback` history entry (that's a feature, not a bug) |
| `mypy app mcp_server` fails after your change | Fix the types — suppressions require an inline justification (Constitution II) |
| Port already in use | Another uvicorn/vite is running; kill it or use another port |

---

## 15. Where to look things up

| Question | Look in |
|---|---|
| "What should feature X do?" | `specs/NNN-x/spec.md` |
| "How is feature X designed?" | `specs/NNN-x/plan.md`, `data-model.md`, `contracts/api.md` |
| "What work was involved?" | `specs/NNN-x/tasks.md` |
| "What are the project rules?" | `.specify/memory/constitution.md` |
| "Where is business rule Y?" | `backend/app/services/` — always |
| "Who may call endpoint Z?" | The router's `require_role(...)` in `backend/app/api/` |
| "What's the exact API?" | http://localhost:8000/docs (live) or `specs/*/contracts/api.md` |
| "What types exist?" | `frontend/src/api/schema.d.ts` (generated — never hand-write) |
| "How was the project built?" | [`docs/spec-driven-development-guide.md`](./spec-driven-development-guide.md) |
