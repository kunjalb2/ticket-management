# Feature 011 backend image (research D5): runtime dependencies ONLY —
# the dev group (pytest, httpx, mypy) is deliberately not installed (FR-003).
# Build context is pre-filtered by .dockerignore (no tests/, no .env).
FROM python:3.12-slim

WORKDIR /srv/app

# Runtime dependency pins mirror backend/pyproject.toml [project].dependencies.
COPY pyproject.toml ./
RUN pip install --no-cache-dir \
    "fastapi>=0.115" \
    "uvicorn[standard]>=0.30" \
    "sqlalchemy[asyncio]>=2.0.30" \
    "greenlet>=3.0" \
    "alembic>=1.13" \
    "asyncmy>=0.2.9" \
    "cryptography>=42" \
    "pydantic>=2.7" \
    "pydantic-settings>=2.3" \
    "argon2-cffi>=23.1" \
    "openai>=1.40"

# Schema lifecycle + admin bootstrap ship with the app (research D2/D6).
COPY alembic.ini ./
COPY alembic/ ./alembic/
COPY scripts/ ./scripts/
COPY app/ ./app/

# Migrations run before the server binds (research D2). The migration step
# retries a bounded number of times to cover the MySQL healthcheck race
# ("ping OK but init incomplete", research D3 / T012); a genuinely broken
# config still fails fast after the cap so the stack never half-starts.
CMD ["sh", "-c", \
     "i=0; until alembic upgrade head; do \
        i=$((i+1)); \
        if [ \"$i\" -ge 10 ]; then \
          echo 'backend boot failed: database not ready or migrations error' >&2; \
          exit 1; \
        fi; \
        echo \"migrations not ready, retry $i/10\" >&2; \
        sleep 3; \
      done; \
      exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
