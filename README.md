# Document Intake Service

## How to run

```bash
docker compose up -d --build
```

The API listens on `http://localhost:8000` and runs Alembic migrations on startup.
If the database is empty on startup, the service automatically schedules an ingestion from the `data/` directory (`DATA_DIR` inside the container, default `/service/data`). This populates the raw/staging/clean tables (equivalent to running `python -m cli.ingest data`).

## Architecture overview

- FastAPI HTTP API (`app/main.py`)
- Postgres for raw/staging/clean data + ingestion logs/errors
- Redis + ARQ worker for async ingestion fan-out/fan-in
- ETL tables:
  - `raw_documents`: raw JSONL lines
  - `stg_documents`: parsed/validated record JSON + validation result
  - clean: `documents`, `authors`, `organizations`, `tags` (+ join tables)

## Assumptions

- Input is JSONL (one JSON object per line).
- `external_id` and `title` are required for a record to be considered valid.
- Duplicate detection is based on a normalized content hash of title/abstract/body.

## What I would improve with more time

- Replace ad-hoc counters with transactional aggregation and expose ingestion-run status endpoints.
- Store uploads in chunked form (or PG large objects) to avoid buffering the full file in memory before enqueueing.
- Add richer validation and a proper reconciliation strategy for updates.

## Database schema (Alembic)

Initial schema is created by Alembic migration:
- `alembic/versions/20260501_0001_initial.py`

## Sample execution log (from `ingestion_logs`)

Example messages you will see for a full run:

```text
INFO  ingestion start source=/service/data files=5
INFO  fanout file=/service/data/documents_1.jsonl
INFO  fanout complete file=/service/data/documents_1.jsonl
WARNING skipped file=/service/data/documents_1.jsonl line=123 error=...
INFO  ingestion end status=completed_with_errors processed=11000 inserted=7414 updated=660 skipped=2926 errors=2926 duplicates=4522 keywords=27843
```

You can fetch logs via API:

```bash
curl http://localhost:8000/api/v1/ingestions/1/logs
```

## Example API usage

Trigger import of all `*.jsonl` in default `data/`:

```bash
curl -X POST http://localhost:8000/api/v1/ingestions
```

Trigger import of one file (path-based):

```bash
curl -X POST http://localhost:8000/api/v1/ingestions \
  -H "Content-Type: application/json" \
  -d '{"file_path":"data/documents_1.jsonl"}'
```

Trigger import by uploading a JSONL file:

```bash
curl -X POST http://localhost:8000/api/v1/ingestions \
  -F "file=@data/documents_1.jsonl"
```

Query documents:

```bash
curl "http://localhost:8000/api/v1/documents?tag=climate&limit=20&offset=0"
```

Aggregated stats:

```bash
curl http://localhost:8000/api/v1/stats
```

## Stats produced

`GET /api/v1/stats` returns counts plus breakdowns by status/tag/organization and top extracted keywords.

## API schema

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Health check |
| `POST` | `/api/v1/ingestions` | Trigger import of a JSONL file or directory |
| `GET` | `/api/v1/documents` | List documents with filters and pagination |
| `GET` | `/api/v1/documents/{id}` | Retrieve one document with related entities |
| `GET` | `/api/v1/stats` | Return aggregate statistics |
| `GET` | `/api/v1/ingestions/{id}/logs` | Return ingestion logs for a run |
