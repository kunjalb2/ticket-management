# Ticket Management System

A full-stack ticket management application: raise tickets, route them through
an approval workflow, assign them manually or with AI, discuss them in
comments, and track them on a Kanban board — with role-based access for
Super Admins, Team Leaders, and Team Members.

> Built feature-by-feature via the Spec-Kit workflow. Every feature's
> specification, plan, and tasks live in `specs/NNN-name/`.

## Tech stack

| Layer | Technologies |
| --- | --- |
| **Backend** (`backend/`) | Python 3.12+, FastAPI (async), SQLAlchemy 2.0 (async), MySQL 8, Alembic |
| **Frontend** (`frontend/`) | React 18, TypeScript (strict), Vite, Tailwind CSS, TanStack Query |
| **AI assignment & assistant** | OpenAI API (optional — degrades gracefully without a key) |
| **Deployment** | Docker Compose (db + backend + frontend) |

## Two ways to run this project

Pick **one** — you don't need both:

- **🐳 Docker (recommended for beginners)** — one command starts the database,
  backend, and frontend together. No Python, Node, or MySQL installation
  required; you only need Docker itself.
- **🛠 Local development** — run each service yourself. Choose this when you
  want to modify the code and see changes live (hot reload, debugger, tests).

---

## 🐳 Option A: Run with Docker

### What you need

- [Docker Desktop](https://www.docker.com/products/docker-desktop/)
  (Windows/macOS) or Docker Engine + the Compose plugin (Linux).
  Verify it works: `docker compose version` prints a version number.

### 1. Start everything

From the **repository root** (the folder containing `docker-compose.yml`):

```bash
# Set the one required password (used for the MySQL root user)
# Windows PowerShell:  $env:MYSQL_ROOT_PASSWORD = "local-dev-only"
# Windows CMD:        set MYSQL_ROOT_PASSWORD=local-dev-only
# Linux / macOS:      export MYSQL_ROOT_PASSWORD=local-dev-only

docker compose up -d --build
```

The first run builds three images and takes a few minutes; later starts are
fast. Check that all three services are healthy:

```bash
docker compose ps
```

You should see `db`, `backend`, and `frontend` all with status
`Up (healthy)`. The backend applies database migrations automatically on
startup — no manual step needed.

### 2. Open the app

Open **http://localhost:8080** in your browser — you'll see the login page.

> Different port? Set `FRONTEND_PORT` in a `.env` file next to
> `docker-compose.yml` (e.g. `FRONTEND_PORT=9090`) and run
> `docker compose up -d` again — no rebuild required.

### 3. Create the first admin account

The app starts with no users. Create the first Super Admin (it refuses if one
already exists):

```bash
docker compose exec -e INITIAL_ADMIN_NAME="System Admin" \
  -e INITIAL_ADMIN_EMAIL=admin@ticket.local \
  -e INITIAL_ADMIN_PASSWORD=change-me-please \
  backend python scripts/create_initial_admin.py
```

Log in at http://localhost:8080 with `admin@ticket.local` /
`change-me-please` (or whatever values you chose above).

> To enable the AI ticket assignment and the Ticket Assistant, add
> `OPENAI_API_KEY=sk-...` to your local `.env` beside `docker-compose.yml`
> and restart. Without a key, everything else works — AI steps record a
> graceful `ai_fallback` history entry instead.

### Everyday Docker commands

| Command | What it does |
| --- | --- |
| `docker compose ps` | Show per-service health status |
| `docker compose logs -f backend` | Follow backend logs |
| `docker compose down` | Stop everything (data is kept) |
| `docker compose up -d` | Start again — your users and tickets are still there |
| `docker compose up -d --build` | Rebuild after pulling code changes (data kept) |
| `docker compose down -v` | ⚠️ **Reset** — stops everything **and deletes all data** |

Data lives in a Docker volume (`db-data`), so stopping and restarting never
loses tickets. Only `down -v` wipes it.

---

## 🛠 Option B: Local development

### What you need

- Python 3.12+ ([python.org](https://www.python.org/downloads/))
- Node 20+ ([nodejs.org](https://nodejs.org/))
- MySQL 8 running locally — default expectation: `root` user with no
  password on `localhost:3306`

> Tip: if you don't want to install MySQL, you can run just the database in
> Docker and the rest locally — see "Hybrid setup" below.

### 1. Database + backend

Commands below use the Windows venv path (`.venv/Scripts/`); on macOS/Linux
substitute `.venv/bin/`.

```bash
cd backend
python -m venv .venv
.venv/Scripts/pip install -e .        # install backend deps
.venv/Scripts/alembic upgrade head    # create the database schema

# Bootstrap the first Super Admin (refuses if one exists):
set INITIAL_ADMIN_NAME=System Admin
set INITIAL_ADMIN_EMAIL=admin@ticket.local
set INITIAL_ADMIN_PASSWORD=change-me-please
.venv/Scripts/python scripts/create_initial_admin.py

.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000
```

The backend serves on http://localhost:8000 (interactive API docs at
`/docs`).

Configuration is environment-driven (Pydantic Settings): `DATABASE_URL`,
`SESSION_TTL_DAYS`, `LOCKOUT_THRESHOLD`, `LOCKOUT_WINDOW_MINUTES`,
`COOKIE_SECURE` (set `true` behind TLS). Copy `backend/.env.example` to
`backend/.env` for personal settings (e.g. `OPENAI_API_KEY`) — secrets are
never committed.

### 2. Frontend

In a **second terminal**:

```bash
cd frontend
npm install
npm run generate-api   # regenerate typed API client from backend /openapi.json
npm run dev            # http://localhost:5173 (proxies /api to :8000)
```

Open http://localhost:5173 and log in with the admin account you created.

The frontend's API types are **generated from the backend's OpenAPI schema** —
after changing any backend endpoint, restart the backend and run
`npm run generate-api`.

### Hybrid setup (Docker database only)

If you'd rather not install MySQL but want live-reload development:

```bash
docker compose up -d db        # start only the MySQL container
```

Then point the backend at it via `DATABASE_URL` in `backend/.env`, e.g.
`mysql+asyncmy://root:local-dev-only@localhost:3306/ticket_management`
(match the password you exported in the Docker step).

## Tests & quality gates

```bash
cd backend  && .venv/Scripts/python -m pytest       # unit + integration tests (needs local MySQL or hybrid db)
cd backend  && .venv/Scripts/python -m mypy app mcp_server     # strict type gate
cd frontend && npm run test                          # component tests (vitest)
cd frontend && npx tsc --noEmit                      # strict type gate
```

Integration tests auto-create and drop a `ticket_management_test` database,
so they never touch your development data.

## Documentation

- Feature specs & plans: `specs/NNN-name/` (build/dependency order matches numbering)
- Docker deployment runbook: `specs/011-docker-deployment/quickstart.md`
- Spec-driven development guide: `docs/spec-driven-development-guide.md`
- Project guide: `docs/project-guide.md`
- Environment configuration: feature 010 — `backend/.env.example`,
  `frontend/.env.example` document every supported setting
