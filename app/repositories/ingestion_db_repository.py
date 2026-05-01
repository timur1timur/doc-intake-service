from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.database import create_db
from app.models import Document, IngestionRun
from app.models.ingestion_run import IngestionError
from app.models.raw_document import RawDocument
from app.repositories.author_repository import AuthorRepository
from app.repositories.base_repository import BaseRepository
from app.repositories.document_repository import DocumentRepository
from app.repositories.ingestion_log_repository import IngestionLogRepository
from app.repositories.ingestion_run_repository import IngestionRunRepository
from app.repositories.organization_repository import OrganizationRepository
from app.repositories.stg_document_repository import StgDocumentRepository
from app.repositories.tag_repository import TagRepository
from app.services.author_normalization import normalize_author_names
from app.services.ingestion_helpers import IngestionHelpers
from app.services.postgres_raw_store import PostgresRawStore
from app.services.raw_store import RawRecord, RawStore


class IngestionDbRepository(BaseRepository):
    def __init__(
        self,
        db,
        *,
        helpers: IngestionHelpers | None = None,
        document_repository: DocumentRepository | None = None,
        author_repository: AuthorRepository | None = None,
        organization_repository: OrganizationRepository | None = None,
        tag_repository: TagRepository | None = None,
        stg_document_repository: StgDocumentRepository | None = None,
        ingestion_run_repository: IngestionRunRepository | None = None,
        log_repo: IngestionLogRepository | None = None,
        raw_store: RawStore | None = None,
    ) -> None:
        super().__init__(db)
        self.helpers = helpers or IngestionHelpers()
        self.document_repository = document_repository or DocumentRepository(db)
        self.author_repository = author_repository or AuthorRepository(db)
        self.organization_repository = organization_repository or OrganizationRepository(db)
        self.tag_repository = tag_repository or TagRepository(db)
        self.stg_document_repository = stg_document_repository or StgDocumentRepository(db)
        self.ingestion_run_repository = ingestion_run_repository or IngestionRunRepository(db)
        self.log_repo = log_repo
        self.raw_store = raw_store or PostgresRawStore(db)

    def ensure_schema(self) -> None:
        create_db()

    def ensure_raw_schema(self) -> None:
        self.raw_store.ensure_schema()

    def write_raw(self, record: RawRecord) -> int | None:
        return self.raw_store.write(record)

    def log(self, *, run_id: int, level: str, message: str) -> None:
        if self.log_repo is None:
            return
        self.log_repo.log(run_id=run_id, level=level, message=message)

    def get_or_create_run(self, *, resolved_source: str, idempotency_key: str) -> tuple[IngestionRun, bool]:
        existing = self.db.scalar(select(IngestionRun).where(IngestionRun.idempotency_key == idempotency_key))
        if existing is not None:
            return existing, False
        run = IngestionRun(source=resolved_source, idempotency_key=idempotency_key, status="queued")
        self.db.add(run)
        self.db.commit()
        self.db.refresh(run)
        return run, True

    def create_run(self, *, source: str, status: str) -> IngestionRun:
        run = IngestionRun(source=source, status=status)
        self.db.add(run)
        self.db.commit()
        self.db.refresh(run)
        return run

    def get_run(self, run_id: int) -> IngestionRun | None:
        return self.db.get(IngestionRun, run_id)

    def save_run(self, run: IngestionRun) -> None:
        self.db.add(run)
        self.db.commit()
        self.db.refresh(run)

    def commit(self) -> None:
        self.db.commit()

    def refresh(self, obj: object) -> None:
        self.db.refresh(obj)

    def rollback(self) -> None:
        self.db.rollback()

    @contextmanager
    def begin_nested(self) -> Iterator[None]:
        with self.db.begin_nested():
            yield

    def get_raw_document(self, raw_document_id: int) -> RawDocument | None:
        return self.db.get(RawDocument, raw_document_id)

    def add_stg_valid(
        self,
        *,
        raw_document_id: int,
        run_id: int,
        external_id: str | None,
        title: str | None,
        record_json: dict | None,
    ) -> None:
        try:
            self.stg_document_repository.add(
                raw_document_id=raw_document_id,
                run_id=run_id,
                is_valid=True,
                error=None,
                external_id=external_id,
                title=title,
                record_json=record_json,
            )
        except IntegrityError:
            self.db.rollback()

    def add_stg_invalid(
        self,
        *,
        raw_document_id: int,
        run_id: int,
        error: str,
        external_id: str | None,
        title: str | None,
        record_json: dict | None,
    ) -> None:
        try:
            self.stg_document_repository.add(
                raw_document_id=raw_document_id,
                run_id=run_id,
                is_valid=False,
                error=error,
                external_id=external_id,
                title=title,
                record_json=record_json,
            )
        except IntegrityError:
            self.db.rollback()

    def add_ingestion_error(
        self,
        *,
        run_id: int,
        raw_document_id: int | None,
        source_file: str,
        line_number: int | None,
        message: str,
        raw_record: str | None,
    ) -> None:
        self.db.add(
            IngestionError(
                run_id=run_id,
                raw_document_id=raw_document_id,
                source_file=source_file,
                line_number=line_number,
                message=message,
                raw_record=raw_record[:2000] if raw_record else None,
            )
        )

    def apply_run_deltas(self, run: IngestionRun, deltas: dict[str, int]) -> None:
        for k, v in deltas.items():
            setattr(run, k, getattr(run, k) + int(v))

    def upsert_document_from_record(
        self,
        record: dict[str, Any],
        *,
        source_file: str,
    ) -> dict[str, int]:
        payload = self.helpers.document_payload(record, source_file=source_file)
        created = False
        updated = False
        duplicate_linked = False
        keywords_count = 0

        document = self.document_repository.find_by_source_external(payload["source_file"], payload["external_id"])
        if document:
            for key, value in payload.items():
                setattr(document, key, value)
            updated = True
        else:
            original = self.document_repository.find_original_by_hash(payload["content_hash"])
            document = Document(**payload)
            if original:
                document.duplicate_of_id = original.id
                duplicate_linked = True
            self.db.add(document)
            try:
                self.db.flush()
                created = True
            except IntegrityError:
                self.db.rollback()
                document = self.document_repository.find_by_source_external(
                    payload["source_file"], payload["external_id"]
                )
                if document is not None:
                    for key, value in payload.items():
                        setattr(document, key, value)
                    updated = True

        document.authors = [
            self.author_repository.get_or_create(name) for name in normalize_author_names(record.get("author_name"))
        ]

        organization_name = self.helpers.parse_organization_name(record.get("organization_name"))
        document.organizations = (
            [self.organization_repository.get_or_create(organization_name)] if organization_name else []
        )
        document.tags = [self.tag_repository.get_or_create(tag) for tag in self.helpers.parse_tags(record.get("tags"))]
        if payload["keywords"]:
            keywords_count = len(payload["keywords"].split(","))

        self.db.flush()

        deltas: dict[str, int] = {}
        if created:
            deltas["records_inserted"] = 1
        elif updated:
            deltas["records_updated"] = 1
        if duplicate_linked:
            deltas["duplicates_found"] = 1
        if keywords_count:
            deltas["keywords_extracted"] = keywords_count
        return deltas
