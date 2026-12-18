# Spec-Driven Development (SDD) Guide

**How this project was built — and how to continue building it.**

> This guide explains the Spec-Driven Development workflow as it was actually practiced
> in this repository. Every claim here maps to a real file or directory you can open and read.
> If you are new to SDD, read this top to bottom; then open `specs/001-user-team-management/`
> and follow along with a real example.

---

## Table of Contents

1. [What is Spec-Driven Development?](#1-what-is-spec-driven-development)
2. [The mindset shift: spec first, code second](#2-the-mindset-shift-spec-first-code-second)
3. [The tooling: Spec-Kit and the speckit skills](#3-the-tooling-spec-kit-and-the-speckit-skills)
4. [The anatomy of a feature folder](#4-the-anatomy-of-a-feature-folder)
5. [The workflow, phase by phase](#5-the-workflow-phase-by-phase)
6. [The constitution: the rules that outrank everything](#6-the-constitution-the-rules-that-outrank-everything)
7. [A real walkthrough: Feature 004 (AI Ticket Assignment)](#7-a-real-walkthrough-feature-004-ai-ticket-assignment)
8. [How the six features were built in order](#8-how-the-six-features-were-built-in-order)
9. [Diagrams: the full SDD pipeline](#9-diagrams-the-full-sdd-pipeline)
10. [How to add a new feature (step-by-step recipe)](#10-how-to-add-a-new-feature-step-by-step-recipe)
11. [Common mistakes and how this project guards against them](#11-common-mistakes-and-how-this-project-guards-against-them)
12. [Glossary](#12-glossary)

---

## 1. What is Spec-Driven Development?

**Spec-Driven Development (SDD)** inverts the traditional coding workflow. Instead of
starting with code and documenting it afterwards, you start with a **executable-quality
specification** and let the specification drive every line of code.

The core idea:

> **The spec is the source of truth. The code is the spec's implementation.**
> If code and spec disagree, one of them is wrong — and the process tells you which.

In traditional development the flow looks like this:

```
Idea → (maybe) brief notes → start coding → code evolves → docs written later (or never)
```

In SDD the flow looks like this:

```
Idea → Constitution check → Specification → Clarification → Plan → Task breakdown
     → Test-first implementation → Validation against the spec
```

### Why SDD? What it buys you

| Benefit | How it shows up in this project |
|---|---|
| **Ambiguity is caught before it is coded** | The `Clarifications` section in each `spec.md` (e.g., 001 resolved "one leader per team" into "many-to-many leadership *before* any code existed") |
| **AI assistants build the *right* thing** | Every `speckit-*` skill feeds the spec to Claude, so the agent works from requirements, not guesses |
| **Every requirement is testable and tested** | Constitution Principle III (non-negotiable test-first) — acceptance scenarios in the spec become the test list in `tasks.md` |
| **Features stay small and independent** | Six features in `specs/`, each delivering standalone value (see [Section 8](#8-how-the-six-features-were-built-in-order)) |
| **Onboarding is trivial** | A newcomer reads `spec.md` for a feature and knows exactly what it does and why — no archaeology through git history |

### SDD vs. traditional approaches

```
┌─────────────────────┬──────────────────────┬──────────────────────────┐
│                     │ Traditional          │ Spec-Driven (this repo)  │
├─────────────────────┼──────────────────────┼──────────────────────────┤
│ First artifact      │ Code                 │ spec.md                  │
│ Source of truth     │ The code             │ The spec + constitution  │
│ Tests               │ Written after        │ Written BEFORE code      │
│ Docs                │ Afterthought         │ The starting point       │
│ Ambiguity resolved  │ During debugging     │ During /speckit-clarify  │
│ AI role             │ "Write me a function"│ "Implement task T042     │
│                     │                      │  from the plan"          │
└─────────────────────┴──────────────────────┴──────────────────────────┘
```

---

## 2. The mindset shift: spec first, code second

Three habits define SDD in this repository:

### Habit 1 — Requirements live in *user stories with priorities*

Every `spec.md` contains user stories in **Given / When / Then** form, each tagged
**P1 / P2 / P3** (must-have / should-have / nice-to-have). Each story has an
**"Independent Test"** — proof it delivers value even if no other story is built.
Example from `specs/001-user-team-management/spec.md`:

```markdown
### User Story 1 - Super Admin provisions teams (Priority: P1)

1. **Given** the Super Admin is signed in, **When** they create a team named
   "PHP" with a description, **Then** the team appears in the team list as
   active with no leader assigned yet.
2. **Given** a team exists with members, **When** the Super Admin assigns two
   Team Leader-role users as its leaders, **Then** the team shows both users
   as leaders simultaneously.
```

These scenarios are not decoration — they become the integration tests
in `backend/tests/integration/` almost verbatim.

### Habit 2 — Ambiguity is resolved by *asking*, not assuming

When a spec is underspecified, the `/speckit-clarify` skill asks up to 5 targeted
questions and encodes the answers back into the spec. Feature 001's spec records
four such Q&A pairs — including the discovery that the original "one leader per
team" reading was wrong. That single clarification changed the data model
(a `team_leaders` join table exists in `backend/app/models/team_leader.py`
*because of a question asked before coding started*).

### Habit 3 — Code without a spec path is a process violation

`CLAUDE.md` states it directly:

> implementation code without a corresponding spec/test path is a process
> violation per the constitution.

If you change behavior governed by a feature's spec, you update the spec artifacts
first, then the code, then the tests. Bug fixes require a regression test that
reproduces the bug **before the fix** (Constitution III).

---

## 3. The tooling: Spec-Kit and the speckit skills

This project uses **GitHub Spec-Kit** (`specify`), installed via the `.specify/`
directory and exposed as slash-command skills in Claude Code.

### Where the machinery lives

| Path | Purpose |
|---|---|
| `.specify/memory/constitution.md` | The project constitution — 9 principles + fixed tech stack + quality gates. The **highest-authority document** in the repo. |
| `.specify/templates/spec-template.md` | Skeleton every `spec.md` starts from |
| `.specify/templates/plan-template.md` | Skeleton every `plan.md` starts from |
| `.specify/templates/tasks-template.md` | Skeleton every `tasks.md` starts from |
| `specs/NNN-name/` | One folder per feature — the actual artifacts |

### The skill pipeline

The `speckit-*` skills form an ordered pipeline. Each takes the output of the
previous stage as its input:

| Skill | Stage | Input → Output | What it produces |
|---|---|---|---|
| `/speckit-constitution` | 0 | Principles → `.specify/memory/constitution.md` | The rulebook (done once, amended via semver) |
| `/speckit-specify` | 1 | Natural-language feature description → `spec.md` | Requirements, user stories, acceptance scenarios, success criteria |
| `/speckit-clarify` | 2 | spec → updated spec | Up to 5 clarification Q&As encoded into the spec |
| `/speckit-plan` | 3 | spec + codebase → `plan.md`, `research.md`, `data-model.md`, `contracts/api.md` | Technical design: architecture decisions, entities, API contract |
| `/speckit-tasks` | 4 | plan → `tasks.md` | Dependency-ordered, test-first task list with `[P]` parallel markers |
| `/speckit-analyze` | 5 | spec + plan + tasks → consistency report | Cross-artifact consistency check (flags coverage gaps, contradictions) |
| `/speckit-checklist` | (opt) | spec → `checklists/` | Domain-specific quality checklists |
| `/speckit-implement` | 6 | tasks.md → working code | Executes tasks in order: test → code → refactor |
| `/speckit-converge` | (later) | code vs. spec → new tasks | Finds gaps between what was built and what was specified |

> **Key insight**: the skills are *not* magic — they are structured prompts that read
> the templates and previous artifacts and write the next artifact. You could run the
> same process by hand; the skills just make it fast, repeatable, and consistent.

---

## 4. The anatomy of a feature folder

Every feature lives in `specs/NNN-name/`. Feature 003 is a complete example:

```
specs/003-ticket-lifecycle/
├── spec.md            ← WHAT & WHY: user stories, acceptance scenarios, requirements
├── plan.md            ← HOW: technical approach, architecture decisions, project structure
├── research.md        ← Evidence: decisions with alternatives considered & rationale
├── data-model.md      ← Entities, fields, relationships, state machines
├── contracts/
│   └── api.md         ← The HTTP API contract: endpoints, request/response shapes,
│   │                     status codes, per-endpoint test matrix
├── tasks.md           ← WHO/WHEN: ordered, test-first task list organized by user story
├── checklists/        ← Quality checklists generated by /speckit-checklist
└── quickstart.md      ← End-to-end manual validation script (curl walkthrough)
```

### What each artifact contains (with real content from this repo)

**`spec.md`** — pure requirements, no technology. Contains:
- Feature branch name and creation date
- **Clarifications** — Q&A sessions that removed ambiguity
- User stories with priority (P1–P3), "Why this priority", "Independent Test",
  and Given/When/Then acceptance scenarios
- **Requirements** section (functional requirements numbered FR-001, FR-002…)
- **Success criteria** — measurable outcomes

**`plan.md`** — the technical design. Contains:
- The language/stack decision (Python 3.12 + FastAPI async, React 18 + TS strict)
- Project structure (the `app/{api,services,schemas,models,core}` layout)
- Which constitution principles apply and how they're satisfied

**`data-model.md`** — the entity design: tables, columns, relationships, indexes,
and (for feature 003) the ticket status transition table that became
`backend/app/services/ticket_state_machine.py`.

**`contracts/api.md`** — every endpoint: method, path, roles allowed, request
schema, response schema, error codes, and the **test matrix** (happy path +
highest-impact error path + role sweep). This is the document the integration
tests were written from.

**`tasks.md`** — the executable plan. Format:

```
- [ ] T010 [P] [US1] Write failing integration test for POST /teams (happy path,
      duplicate-name error, role sweep: Super Admin allowed / Team Member 403)
      in backend/tests/integration/test_teams_api.py
- [ ] T011 [US1] Implement POST /teams handler + team_service.create_team
      (minimal code to make T010 pass)
```

Note the properties:
- `[P]` = can run in parallel (touches different files)
- `[US1]` = which user story the task belongs to
- **Test tasks come FIRST in every story phase** — Constitution III, enforced structurally
- Phases: Setup → Foundational (auth) → US1 → US2 → … → Polish

---

## 5. The workflow, phase by phase

Here is the full lifecycle of one feature as actually executed in this repo:

### Phase 0 — Constitution (done once, amended over time)

Before the first feature, the team wrote `.specify/memory/constitution.md`.
It has been amended once since: v1.1.0 → v1.2.0 added Principles VIII
(Routed, Refresh-Safe Pages) and IX (Dedicated Create/Edit Flows) during
feature 006 — and the amendment synced the tech stack section (React Router
added) in the same edit. Amendments follow semver and include a Sync Impact
Report comment at the top of the file.

### Phase 1 — `/speckit-specify`: capture the idea

You type a natural-language description ("Build AI-based ticket assignment…").
The skill:
1. Assigns the next feature number (`004-ai-ticket-assignment`)
2. Creates `specs/004-ai-ticket-assignment/spec.md` from the template
3. Writes your description verbatim into the **Input** field
4. Drafts user stories with priorities and acceptance scenarios
5. Marks ambiguous points for clarification

**Human review point**: read the draft spec. Correct the priorities and stories.
The spec is written in *domain language only* — no mention of FastAPI, React, or tables.

### Phase 2 — `/speckit-clarify`: kill ambiguity

The skill reads the spec, finds underspecified areas, and asks up to 5
high-signal questions. Answers are written back into the spec's `## Clarifications`
section. Feature 001 recorded four answers this way (leadership is many-to-many;
leaders need not be members; no leader min/max).

**Human review point**: these questions are where domain expertise matters most.
A wrong answer here becomes wrong code later — review each one.

### Phase 3 — `/speckit-plan`: design the solution

The skill reads the spec **plus the existing codebase** and produces `plan.md`,
`research.md`, `data-model.md`, and `contracts/api.md`. This is where SDD touches
reality: the plan must reuse existing models, follow the constitution's stack,
and define exactly how the new feature plugs into `core/dependencies.py` auth,
the services layer, etc.

Feature 004's plan, for example, decided:
- Where AI assignment runs (a background task, not inline in the request)
- The seam for testability (`_factory` module-level session factory that tests rebind)
- The failure policy (every failure → `ai_fallback` history entry, never an exception)

**Human review point**: check the plan against the constitution. Feature 004's plan
explicitly cites Principle VII (AI decisions require human override) and shows where
the override + audit trail live.

### Phase 4 — `/speckit-tasks`: break it into ordered work

The skill converts plan → `tasks.md`: dependency-ordered, grouped by user story,
test tasks first, `[P]` markers for parallelizable work, and explicit file paths
for every task. The contract test matrix from `contracts/api.md` becomes the
integration-test task list.

### Phase 5 — `/speckit-analyze`: consistency gate

A non-destructive cross-check: does every FR-xxx in the spec have tasks? Does every
task trace to a requirement? Do plan and tasks contradict each other? Does anything
violate the constitution? Fix findings before implementing.

### Phase 6 — `/speckit-implement`: build it test-first

The skill executes tasks in order. For each behavior:

```
1. Write the failing test        (RED)
2. Verify it fails for the right reason
3. Write minimal implementation  (GREEN)
4. Refactor with tests green     (REFACTOR)
```

Because tasks reference exact file paths, this phase is almost mechanical.
Quality gates run at the end (see [Section 6](#6-the-constitution-the-rules-that-outrank-everything)).

### Phase 7 — Validate against the spec

The feature's `quickstart.md` gives a manual end-to-end walkthrough (signup,
create teams, raise tickets…) — this repo also has `scripts/e2e_validate.py`
and `scripts/quickstart_003_walk.py` that automate exactly that against a live
backend on :8000. The feature is done when the automated tests pass **and** the
spec's success criteria are demonstrably met.

---

## 6. The constitution: the rules that outrank everything

`.specify/memory/constitution.md` is v1.2.0 and is the highest-authority document —
it wins over any plan, preference, or convenience. Nine principles:

| # | Principle | One-line summary |
|---|---|---|
| I | **Simplicity First** | Simplest design that satisfies the current requirement; YAGNI rejected in review |
| II | **Type Safety Everywhere** | mypy strict + Pydantic v2 backend; TS strict frontend; generated types are the single source of truth |
| III | **Test-First Development** (NON-NEGOTIABLE) | Failing test → minimal implementation → refactor; bug fixes need a regression test |
| IV | **Clean API Contract** | OpenAPI schema is the ONLY frontend↔backend contract; no leaks around it |
| V | **Async by Default** | All I/O async; schema changes only via Alembic; no in-process state |
| VI | **Simple, Transparent Data Flow** | One readable path: request schema → service → model → response schema |
| VII | **AI Decisions Require Human Override** | AI recommendations are advisory; overrides recorded with the original recommendation |
| VIII | **Routed, Refresh-Safe Pages** | Every primary view has its own URL; refresh never resets state |
| IX | **Dedicated Create/Edit Flows** | Create/edit in a modal or dedicated route — never inline in a list |

Plus a **fixed technology stack** (FastAPI, SQLAlchemy 2.0, MySQL, Alembic, pytest /
React strict TS, Vite, Tailwind, React Router, TanStack Query) and **six quality
gates** every change must pass before merge:

1. Tests written first, passing
2. `mypy` (backend) and `tsc --noEmit` (frontend) clean
3. Alembic migrations upgrade *and* downgrade cleanly
4. OpenAPI schema and frontend types in sync
5. Simplicity review — every dependency justified
6. Routing/form-flow review for frontend view changes

> **Why this matters for SDD**: the constitution is what makes the specs *enforceable*.
> `speckit-analyze` and `speckit-checklist` outputs are expected to cite principle
> numbers, and `/speckit-implement` refuses shortcuts (it will write the test first
> because Principle III says it must).

---

## 7. A real walkthrough: Feature 004 (AI Ticket Assignment)

The best way to internalize the workflow is to trace one feature end to end.

### Step 1 — Input (one sentence of intent)

From `specs/004-ai-ticket-assignment/spec.md`:

> "When a ticket reaches the assignment stage, call the OpenAI API with: ticket
> category, ticket description, and the skill/bio profiles of all active Support
> Team members. AI returns a ranked recommendation… If the OpenAI API call fails
> or times out, the system MUST fall back gracefully to the manual assignment
> flow from 003…"

### Step 2 — Spec hardening

The spec transformed that sentence into testable stories:
- **US1 (P1)**: ticket auto-assigned to best-matched member, reasoning visible
- **US2**: Super Admin / Support Team Leader override with both recommendation
  and override recorded in history (this is Constitution VII turned into requirements)
- **US3**: API failure → graceful degradation to manual flow, ticket never blocked

Each with Given/When/Then scenarios and an Independent Test.

### Step 3 — Plan decisions

The plan made these calls (visible in `specs/004-ai-ticket-assignment/plan.md`):

| Decision | Choice | Rationale |
|---|---|---|
| When does AI run? | Background task after create/approve — not in the request path | Principle V; ticket creation must never block on OpenAI |
| How is it testable without real API calls? | `openai_client_adapter` returns typed Pydantic output; tests substitute it | Principle II; deterministic tests |
| What if every path fails? | Degrade to an `ai_fallback` history entry; **no exception escapes** `run_for_ticket` | Spec US3 |
| How does the background task get a DB session? | Module-level `_factory` seam that integration tests rebind | Simple, testable (Principle I) |

### Step 4 — Tasks

`tasks.md` ordered the work: adapter contract tests first, then the service
(assignment + fallback paths), then history/audit tests for the override path,
then wiring into `ticket_service` and the background task.

### Step 5 — Result in code

You can see the finished implementation directly mirrors the artifacts:

```
backend/app/services/
├── ai_assignment_service.py    ← orchestrates: gather profiles → call AI → assign or fallback
├── openai_client_adapter.py    ← the typed boundary to OpenAI
└── ticket_service.py           ← assign_ticket_ai / manual reassignment (override path)
```

And the tests in `backend/tests/integration/` cover exactly what the spec's
acceptance scenarios described — including the "simulate API failure" scenario.

---

## 8. How the six features were built in order

The `specs/` numbering is also the dependency order — each feature built on the
last, each delivering standalone value:

| # | Feature | Depends on | Delivers |
|---|---|---|---|
| 001 | **User & Team Management** | — | Roles (Super Admin / Team Leader / Team Member), teams with many-to-many leadership, roster visibility, skill profiles, server-side role enforcement, cookie sessions |
| 002 | **Issue Category Management** | 001 | Categories with active flag + "Needs Approval" flag |
| 003 | **Ticket Lifecycle** | 001, 002 | Ticket creation, immutable history, approval workflow, manual assignment, the status state machine (`OPEN → PENDING_APPROVAL → IN_PROGRESS → ON_HOLD → DONE/REJECTED`) |
| 004 | **AI Ticket Assignment** | 003 | OpenAI-backed recommendation, auto-assign, audited human override, graceful fallback |
| 005 | **Dashboards, Ticket Listing & Reporting** | 003, 004 | Role-scoped dashboards, shared ticket list with combinable filters, sort, permission scoping |
| 006 | **Frontend UI Modernization** | 005 (presentation only) | URL-routed refresh-safe views, modal/dedicated-route create/edit, design system, charts, toasts, accessibility — backend unchanged |

This ordering is itself an SDD lesson: **each spec was small enough to finish,
and each one's "Independent Test" proved value before the next began.**

---

## 9. Diagrams: the full SDD pipeline

### 9.1 The end-to-end SDD flow for one feature

```mermaid
flowchart TD
    A["💡 Feature idea<br/>(natural language)"] --> B{"/speckit-specify"}
    B --> C["specs/NNN-name/spec.md<br/>user stories · priorities ·<br/>Given/When/Then scenarios"]
    C --> D{"/speckit-clarify"}
    D -->|"≤5 targeted questions"| E["Clarifications encoded<br/>back into spec.md"]
    E --> F{"/speckit-plan"}
    F -->|"reads spec +<br/>existing codebase"| G["plan.md · research.md<br/>data-model.md · contracts/api.md"]
    G --> H{"/speckit-tasks"}
    H --> I["tasks.md<br/>ordered · test-first ·<br/>[P] parallel markers"]
    I --> J{"/speckit-analyze"}
    J -->|"consistency +<br/>constitution check"| K{"✅ Artifacts<br/>consistent?"}
    K -->|"no"| G
    K -->|"yes"| L{"/speckit-implement"}
    L --> M["🔁 TDD loop per task:<br/>RED failing test<br/>GREEN minimal code<br/>REFACTOR clean"]
    M --> N["Quality gates:<br/>pytest · mypy · tsc ·<br/>migrations · contract sync"]
    N -->|"fail"| M
    N --> O["quickstart.md /<br/>scripts/e2e_validate.py<br/>end-to-end validation"]
    O -->|"success criteria met"| P["🎉 Feature complete"]

    style A fill:#fef3c7,stroke:#d97706
    style C fill:#dbeafe,stroke:#2563eb
    style G fill:#e0e7ff,stroke:#4f46e5
    style I fill:#dcfce7,stroke:#16a34a
    style P fill:#d1fae5,stroke:#059669
```

### 9.2 How the constitution governs every stage

```mermaid
flowchart LR
    CONST[".specify/memory/<br/>constitution.md<br/>(v1.2.0 — highest authority)"]

    CONST -->|"principles constrain"| SPEC["spec.md<br/>(e.g. VII forces the<br/>override/audit story)"]
    CONST -->|"stack fixed by"| PLAN["plan.md<br/>(FastAPI · SQLAlchemy ·<br/>React strict · TanStack)"]
    CONST -->|"III forces test tasks first"| TASKS["tasks.md"]
    CONST -->|"analyze cites<br/>principle numbers"| AN["/speckit-analyze<br/>+ /speckit-checklist"]
    CONST -->|"6 quality gates"| IMPL["/speckit-implement<br/>+ code review"]

    SPEC --> PLAN --> TASKS --> AN --> IMPL

    style CONST fill:#fee2e2,stroke:#dc2626,stroke-width:2px
    style SPEC fill:#dbeafe,stroke:#2563eb
    style PLAN fill:#e0e7ff,stroke:#4f46e5
    style TASKS fill:#dcfce7,stroke:#16a34a
    style IMPL fill:#fef9c3,stroke:#ca8a04
```

### 9.3 Traceability: one requirement, followed all the way down

This is the single most important property of SDD — every artifact links
back to a requirement:

```mermaid
flowchart TD
    FR["spec.md · US2:<br/>'Super Admin or Support Team Leader can<br/>override the AI recommendation; both the<br/>original AI recommendation and the override<br/>MUST be stored in ticket history'"]

    FR --> CONSTIT["Constitution VII:<br/>AI decisions require human override"]
    FR --> CONTRACT["contracts/api.md:<br/>POST /tickets/{id}/assign<br/>+ POST /tickets/{id}/reassign<br/>role sweep: which roles may call"]
    FR --> DM["data-model.md:<br/>ticket_history table records<br/>actor · action · from → to ·<br/>ai recommendation payload"]
    FR --> TASK["tasks.md · T0xx [US2]:<br/>'failing test: override records both<br/>recommendation and human decision'"]
    CONTRACT --> TASK
    DM --> TASK

    TASK --> TEST["backend/tests/integration/<br/>ticket assignment override tests"]
    TASK --> CODE["services/ticket_service.py ·<br/>assign_ticket_ai + reassign"]
    CODE --> MODEL["models/ticket_history.py"]

    style FR fill:#dbeafe,stroke:#2563eb,stroke-width:2px
    style CONSTIT fill:#fee2e2,stroke:#dc2626
    style TEST fill:#dcfce7,stroke:#16a34a
    style CODE fill:#fef9c3,stroke:#ca8a04
```

### 9.4 Feature sequencing over time

```mermaid
timeline
    title Build order — each feature delivered value on its own
    2026-10-30 : 001 User & Team Management (roles, teams, roster, auth)
               : 002 Issue Category Management
               : 003 Ticket Lifecycle (state machine, history, approvals)
    2026-10-31 : 004 AI Ticket Assignment (OpenAI + fallback + override)
               : 005 Dashboards, Listing & Reporting
    2026-11-01 : 006 Frontend UI Modernization (constitution v1.1.0 → v1.2.0)
```

---

## 10. How to add a new feature (step-by-step recipe)

Suppose you want to add "File attachments on tickets".

```text
1.  Type:  /speckit-specify Add file attachments to tickets: members attach
           files when creating a ticket; leaders/admins can download them.
           → review specs/007-ticket-attachments/spec.md, fix priorities

2.  Type:  /speckit-clarify
           → answer the questions (max file size? file types? who can delete?)

3.  Type:  /speckit-plan
           → review plan.md + data-model.md (new table? migration?) and
             contracts/api.md (new endpoints, test matrix)

4.  Check the plan against .specify/memory/constitution.md yourself:
       - migrations via Alembic? (V)      - typed end to end? (II)
       - service-layer business rules? (VI) - roles via require_role? (IV)

5.  Type:  /speckit-tasks
           → confirm test tasks precede implementation tasks per story

6.  Type:  /speckit-analyze   → fix any findings before writing code

7.  Type:  /speckit-implement
           → let it run; it writes failing tests first, then code

8.  Run the gates:
       cd backend  && .venv/Scripts/python -m pytest
       cd backend  && .venv/Scripts/python -m mypy app mcp_server
       cd frontend && npm run test && npx tsc --noEmit

9.  If an endpoint changed: restart backend, then
       cd frontend && npm run generate-api

10. Validate end-to-end:  scripts/e2e_validate.py  (or a new quickstart walk)
```

**Rules of the road while doing this** (from `CLAUDE.md`):
- Never bypass the speckit skills for a feature built "via that flow".
- Behavior governed by an existing spec? Update the spec artifacts *first*.
- Bug fix? Write the regression test that reproduces the bug *before* fixing it.
- Never hand-write frontend types that exist in `src/api/schema.d.ts`.

---

## 11. Common mistakes and how this project guards against them

| Mistake | Guard in this repo |
|---|---|
| Writing vague specs ("the system should handle teams well") | Template mandates numbered FR-xxx requirements and Given/When/Then scenarios |
| Resolving ambiguity by guessing while coding | `/speckit-clarify` runs *before* planning; answers are recorded in the spec |
| Skipping tests or writing them after | Constitution III (non-negotiable); `tasks.md` structurally puts test tasks first |
| Letting frontend/backend types drift | Principle IV + `npm run generate-api` — types are generated from `/openapi.json` |
| Business rules leaking into route handlers | Routers stay thin; rules live in `services/` (Principle VI); roles only via `core/dependencies.require_role` |
| AI quietly making final decisions | Principle VII — advisory only, override recorded in history with the recommendation |
| Schema drift outside migrations | Principle V — Alembic only; gates check upgrade/downgrade |
| Views trapped in tabs, lost on refresh | Principle VIII — primary views must be URL-routed; component tests verify it |
| Scope creep / speculative features | Principle I — simplicity review gate; "easy to delete" is the completion bar |

---

## 12. Glossary

| Term | Meaning |
|---|---|
| **SDD** | Spec-Driven Development — specifications precede and drive implementation |
| **Spec-Kit** | GitHub's toolkit (`specify`) providing the templates and workflow; installed in `.specify/` |
| **Constitution** | `.specify/memory/constitution.md` — the project's highest-authority rules |
| **Artifact** | A process document: `spec.md`, `plan.md`, `tasks.md`, `data-model.md`, `contracts/api.md`, `quickstart.md` |
| **User story (US1, US2…)** | A slice of functionality with a priority and independent test |
| **Acceptance scenario** | Given/When/Then statement that becomes a test |
| **FR-xxx** | Functional requirement number in a spec |
| **Contract** | The HTTP API definition in `contracts/` and its generated OpenAPI types |
| **`[P]` task** | A task with no file conflicts — can run in parallel |
| **RED / GREEN / REFACTOR** | The TDD cycle mandated by Constitution III |
| **Quality gate** | A check every change passes before merge (6 of them — see Section 6) |

---

*Next: read [`project-guide.md`](./project-guide.md) for what this system actually
does, how to run it, and a Python learning path through the codebase.*
