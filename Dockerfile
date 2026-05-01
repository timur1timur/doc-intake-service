FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PIP_NO_CACHE_DIR=1

WORKDIR /service

COPY pyproject.toml README.md ./
COPY alembic.ini ./alembic.ini
COPY alembic ./alembic
COPY app ./app
COPY cli ./cli
COPY data ./data
COPY tests ./tests

RUN pip install --upgrade pip \
    && pip install ".[dev]" \
    && mkdir -p /service/logs \
    && useradd --create-home --shell /bin/bash appuser \
    && chown -R appuser:appuser /service

USER appuser

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
