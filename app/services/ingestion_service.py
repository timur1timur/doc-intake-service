from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.models import IngestionRun
from app.models.ingestion_run import utc_now
from app.models.raw_document import RawDocument
from app.repositories.author_repository import AuthorRepository
from app.repositories.document_repository import DocumentRepository
from app.repositories.ingestion_db_repository import IngestionDbRepository
from app.repositories.ingestion_log_repository import IngestionLogRepository
from app.repositories.ingestion_run_repository import IngestionRunRepository
from app.repositories.organization_repository import OrganizationRepository
from app.repositories.stg_document_repository import StgDocumentRepository
from app.repositories.tag_repository import TagRepository
from app.services.ingestion_helpers import IngestionHelpers
from app.services.raw_store import RawRecord, RawStore


def _utc_now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


_helpers = IngestionHelpers()


def _input_files(source: str) -> list[Path]:
    return _helpers.input_files(source)


def _resolve_source(source: str) -> str:
    return _helpers.resolve_source(source)


def _source_fingerprint(source: str) -> str:
    return _helpers.source_fingerprint(source)


class IngestionService:
    def __init__(
        self,
        db: Session,
        *,
        document_repository: DocumentRepository | None = None,
        author_repository: AuthorRepository | None = None,
        organization_repository: OrganizationRepository | None = None,
        tag_repository: TagRepository | None = None,
        stg_document_repository: StgDocumentRepository | None = None,
        ingestion_run_repository: IngestionRunRepository | None = None,
        log_repo: IngestionLogRepository | None = None,
        raw_store: RawStore | None = None,
        ingestion_db_repository: IngestionDbRepository | None = None,
        helpers: IngestionHelpers | None = None,
    ) -> None:
        self.helpers = helpers or _helpers
        self.repo = ingestion_db_repository or IngestionDbRepository(
            db,
            helpers=self.helpers,
            document_repository=document_repository,
            author_repository=author_repository,
            organization_repository=organization_repository,
            tag_repository=tag_repository,
            stg_document_repository=stg_document_repository,
            ingestion_run_repository=ingestion_run_repository,
            log_repo=log_repo,
            raw_store=raw_store,
        )

    def get_or_create_run(self, source: str) -> tuple[IngestionRun, bool]:
        self.repo.ensure_schema()
        if source.startswith("upload:"):
            resolved_source = source
            key = source.split(":", 1)[1]
        else:
            resolved_source = self.helpers.resolve_source(source)
            key = self.helpers.source_fingerprint(resolved_source)
        return self.repo.get_or_create_run(resolved_source=resolved_source, idempotency_key=key)

    def process_raw_document(self, *, run_id: int, raw: RawDocument) -> dict[str, int]:
        deltas: dict[str, int] = {"records_processed": 1}
        external_id: str | None = None
        title: str | None = None
        parsed: dict | None = None
        try:
            parsed = json.loads(raw.raw_json)
            record = self.helpers.validate_record(parsed)
            external_id = self.helpers.clean_text(record.get("external_id"))
            title = self.helpers.clean_text(record.get("title"))

            self.repo.add_stg_valid(
                raw_document_id=int(raw.id),
                run_id=run_id,
                external_id=external_id,
                title=title,
                record_json=parsed,
            )

            with self.repo.begin_nested():
                upd = self.repo.upsert_document_from_record(record, source_file=raw.source_file)
            for k, v in upd.items():
                deltas[k] = deltas.get(k, 0) + int(v)
            return deltas
        except Exception as exc:
            try:
                self.repo.add_stg_invalid(
                    raw_document_id=int(raw.id),
                    run_id=run_id,
                    error=str(exc),
                    external_id=external_id,
                    title=title,
                    record_json=parsed,
                )
            except Exception:
                pass

            self.repo.add_ingestion_error(
                run_id=run_id,
                raw_document_id=int(raw.id),
                source_file=raw.source_file,
                line_number=raw.line_number,
                message=str(exc),
                raw_record=raw.raw_json,
            )
            self.repo.log(run_id=run_id, level="warning", message=f"skipped file={raw.source_file} line={raw.line_number} error={exc}")
            deltas["records_skipped"] = deltas.get("records_skipped", 0) + 1
            deltas["errors_count"] = deltas.get("errors_count", 0) + 1
            return deltas

    def ingest_source(self, source: str, *, run_id: int | None = None) -> IngestionRun:
        # CLI / inline ingestion mode. HTTP ingestion uses ARQ fan-out/fan-in.
        self.repo.ensure_schema()
        self.repo.ensure_raw_schema()
        resolved_source = self.helpers.resolve_source(source)

        run = self.repo.get_run(run_id) if run_id is not None else None
        if run is None:
            run = self.repo.create_run(source=resolved_source, status="running")
        else:
            run.source = resolved_source
            run.status = "running"
            self.repo.save_run(run)

        files = self.helpers.input_files(resolved_source)
        self.repo.log(run_id=run.id, level="info", message=f"ingestion start source={resolved_source} files={len(files)}")
        if not files:
            run.status = "failed"
            run.ended_at = utc_now()
            self.repo.add_ingestion_error(
                run_id=run.id,
                raw_document_id=None,
                source_file=resolved_source,
                line_number=None,
                message="no JSONL files found",
                raw_record=None,
            )
            run.errors_count += 1
            run.records_skipped += 1
            self.repo.save_run(run)
            return run

        try:
            for file_path in files:
                file_path = file_path.resolve()
                self.repo.log(run_id=run.id, level="info", message=f"reading file={file_path}")
                if not file_path.exists():
                    self.repo.add_ingestion_error(
                        run_id=run.id,
                        raw_document_id=None,
                        source_file=str(file_path),
                        line_number=None,
                        message="file does not exist",
                        raw_record=None,
                    )
                    run.errors_count += 1
                    run.records_skipped += 1
                    self.repo.log(run_id=run.id, level="error", message=f"missing file={file_path}")
                    continue
                with file_path.open(encoding="utf-8") as handle:
                    for line_number, line in enumerate(handle, 1):
                        line = line.strip()
                        if not line:
                            continue
                        raw_document_id = self.repo.write_raw(
                            RawRecord(
                                run_id=run.id,
                                source_file=str(file_path),
                                line_number=line_number,
                                raw_json=line,
                                inserted_at=_utc_now(),
                            )
                        )
                        if raw_document_id is None:
                            raise RuntimeError("raw_document_id is None")
                        raw = self.repo.get_raw_document(int(raw_document_id))
                        if raw is None:
                            raise RuntimeError("raw document row missing after insert")
                        deltas = self.process_raw_document(run_id=run.id, raw=raw)
                        self.repo.apply_run_deltas(run, deltas)
                        if run.records_processed and run.records_processed % 1000 == 0:
                            self.repo.commit()
                            self.repo.log(run_id=run.id, level="info", message=f"progress records_processed={run.records_processed}")
            run.status = "completed" if run.errors_count == 0 else "completed_with_errors"
        except Exception:
            run.status = "failed"
            raise
        finally:
            run.ended_at = utc_now()
            self.repo.save_run(run)
            self.repo.log(
                run_id=run.id,
                level="info",
                message=(
                    "ingestion end "
                    f"status={run.status} processed={run.records_processed} inserted={run.records_inserted} "
                    f"updated={run.records_updated} skipped={run.records_skipped} errors={run.errors_count} "
                    f"duplicates={run.duplicates_found} keywords={run.keywords_extracted}"
                ),
            )
        return run
