# syntax=docker/dockerfile:1
FROM ghcr.io/astral-sh/uv:python3.11-bookworm-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/services/api \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

WORKDIR /app

COPY services/api/pyproject.toml services/api/uv.lock /app/services/api/
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --project services/api --frozen --no-dev --no-install-project

COPY services/api/app /app/services/api/app
COPY services/api/migrations /app/services/api/migrations
COPY services/api/alembic.ini /app/services/api/alembic.ini

EXPOSE 8000

CMD ["sh", "-c", "services/api/.venv/bin/alembic -c services/api/alembic.ini upgrade head && services/api/.venv/bin/uvicorn --app-dir services/api app.main:app --host 0.0.0.0 --port 8000"]
