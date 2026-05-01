from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.models import RawDocument
from app.services.raw_store import RawRecord, RawStore


class PostgresRawStore(RawStore):
    def __init__(self, db: Session) -> None:
        self.db = db

    def ensure_schema(self) -> None:
        # Schema is managed by SQLAlchemy `create_all`.
        return

    def write(self, record: RawRecord) -> int:
        existing_id = self.db.scalar(
            select(RawDocument.id).where(
                RawDocument.run_id == record.run_id,
                RawDocument.source_file == record.source_file,
                RawDocument.line_number == record.line_number,
            )
        )
        if existing_id is not None:
            return int(existing_id)

        raw = RawDocument(
            run_id=record.run_id,
            source_file=record.source_file,
            line_number=record.line_number,
            raw_json=record.raw_json,
            inserted_at=record.inserted_at,
        )
        self.db.add(raw)
        try:
            self.db.flush()
        except IntegrityError:
            # Another transaction (or retry) already inserted this row.
            self.db.rollback()
            existing_id = self.db.scalar(
                select(RawDocument.id).where(
                    RawDocument.run_id == record.run_id,
                    RawDocument.source_file == record.source_file,
                    RawDocument.line_number == record.line_number,
                )
            )
            if existing_id is None:
                raise
            return int(existing_id)
        return int(raw.id)
