FROM docker.io/library/python:3.13-slim-bookworm AS builder
COPY --from=ghcr.io/astral-sh/uv:0.8.22 /uv /bin/uv
WORKDIR /srv
COPY pyproject.toml ./
RUN uv venv && uv pip install --no-cache -r pyproject.toml

FROM docker.io/library/python:3.13-slim-bookworm
WORKDIR /srv
ENV PATH="/srv/.venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN useradd --uid 10001 --create-home booking
COPY --from=builder /srv/.venv .venv
COPY --chown=booking app app
COPY --chown=booking migrations migrations
COPY --chown=booking stub_calendar stub_calendar
COPY --chown=booking alembic.ini openapi.yaml ./
USER booking
CMD ["sh", "-ec", "alembic upgrade head && python -m app.seed && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
