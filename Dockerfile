FROM python:3.13-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md ./
COPY app ./app
COPY pricing_api ./pricing_api
COPY migrations ./migrations
COPY alembic.ini ./

RUN pip install --upgrade pip && pip install .

FROM base AS app
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]

FROM base AS worker
CMD ["python", "-m", "app.workers.consumer"]

FROM base AS pricing-api
EXPOSE 8001
CMD ["uvicorn", "pricing_api.main:app", "--host", "0.0.0.0", "--port", "8001"]
