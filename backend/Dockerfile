FROM ghcr.io/astral-sh/uv:0.8.22 AS uv

FROM python:3.13-slim

COPY --from=uv /uv /uvx /usr/local/bin/

ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_COMPILE_BYTECODE=1 \
    PATH="/opt/venv/bin:$PATH" \
    PYTHONPATH=/app \
    HF_HOME=/cache/huggingface

WORKDIR /app

COPY backend/ /app/backend/

RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

RUN uv sync --project /app/backend --frozen --no-dev --no-cache \
    && useradd --create-home --uid 10001 app \
    && mkdir -p /app/uploads /cache/huggingface \
    && chown -R app:app /app/uploads /cache/huggingface

USER app

EXPOSE 8000

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
