# Ticket Management System

User & Team Management foundation for a Ticket Management System
(spec: `specs/001-user-team-management/`).

- **Backend**: Python 3.12+, FastAPI (async), SQLAlchemy 2.0 (async), MySQL, Alembic — in `backend/`
- **Frontend**: React 18 + TypeScript (strict), Vite, Tailwind CSS, TanStack Query — in `frontend/`

## Prerequisites

- Python 3.12+ and Node 20+
- MySQL 8 running locally (default: `root` with no password on `localhost:3306`)

## Setup

### 1. Database + backend

```bash
cd backend
python -m venv .venv
.venv/Scripts/pip install -e .        # Linux: .venv/bin/pip install -e .
.venv/Scripts/alembic upgrade head    # create schema

# Bootstrap the first Super Admin (refuses if one exists):
set INITIAL_ADMIN_NAME=System Admin
set INITIAL_ADMIN_EMAIL=admin@ticket.local
set INITIAL_ADMIN_PASSWORD=change-me-please
.venv/Scripts/python scripts/create_initial_admin.py

.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000
```

Configuration is environment-driven (Pydantic Settings): `DATABASE_URL`,
`SESSION_TTL_DAYS`, `LOCKOUT_THRESHOLD`, `LOCKOUT_WINDOW_MINUTES`,
`COOKIE_SECURE` (set `true` behind TLS). Secrets are never committed.

### 2. Frontend

```bash
cd frontend
npm install
npm run generate-api   # regenerate typed API client from backend /openapi.json
npm run dev            # http://localhost:5173 (proxies /api to :8000)
```

The frontend's API types are **generated from the backend's OpenAPI schema** —
after changing any endpoint, restart the backend and run `npm run generate-api`.

## Tests & quality gates

```bash
cd backend  && .venv/Scripts/python -m pytest       # 70 unit + integration tests
cd backend  && .venv/Scripts/python -m mypy app     # strict type gate
cd frontend && npm run test                          # 18 component tests (vitest)
cd frontend && npx tsc --noEmit                      # strict type gate
```

## Documentation

- Spec: `specs/001-user-team-management/spec.md`
- API contract: `specs/001-user-team-management/contracts/api.md`
- Data model: `specs/001-user-team-management/data-model.md`
- End-to-end validation: `specs/001-user-team-management/quickstart.md`
