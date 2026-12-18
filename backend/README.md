# Backend

FastAPI + SQLAlchemy 2.0 (async) + MySQL + Alembic.

## Layout

- `app/api/` — routers (thin: auth wiring, status codes)
- `app/core/` — settings, database, security, auth dependencies (`require_role`)
- `app/models/` — SQLAlchemy 2.0 typed models
- `app/schemas/` — Pydantic v2 request/response schemas (OpenAPI source of truth)
- `app/services/` — business rules (leader eligibility, last-admin guard, lockout)
- `alembic/` — migrations (`alembic upgrade head` / `downgrade base`)
- `scripts/create_initial_admin.py` — first Super Admin bootstrap
- `tests/` — `unit/` service rules, `integration/` API contract tests
  (test database `ticket_management_test` is created/dropped automatically)

## Commands

```bash
alembic upgrade head
python scripts/create_initial_admin.py   # requires INITIAL_ADMIN_* env vars
uvicorn app.main:app --reload --port 8000
pytest
mypy app mcp_server   # strict
```
