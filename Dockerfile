FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_NO_DEV=1 \
    PATH="/opt/venv/bin:$PATH"

# uv is the only tool needed to resolve and install the locked environment.
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /uvx /bin/

WORKDIR /app

# Dependencies first so layer caching survives source edits.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

COPY . .
RUN chmod +x docker/entrypoint.sh

EXPOSE 8000

# entrypoint applies Alembic migrations once, then execs the server command.
ENTRYPOINT ["/app/docker/entrypoint.sh"]
CMD ["fastapi", "run", "--host", "0.0.0.0", "--port", "8000"]
