from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models.ingestion_upload import IngestionUpload
from app.repositories.base_repository import BaseRepository


class IngestionUploadRepository(BaseRepository):
    def get_by_sha256(self, sha256: str) -> IngestionUpload | None:
        return self.db.scalar(select(IngestionUpload).where(IngestionUpload.sha256 == sha256))

    def get_or_create(
        self,
        *,
        sha256: str,
        content: bytes,
        filename: str | None,
        content_type: str | None,
    ) -> IngestionUpload:
        existing = self.get_by_sha256(sha256)
        if existing is not None:
            return existing

        upload = IngestionUpload(
            sha256=sha256,
            content=content,
            filename=filename,
            content_type=content_type,
            size_bytes=len(content),
        )
        self.db.add(upload)
        try:
            self.db.flush()
        except IntegrityError:
            self.db.rollback()
            existing = self.get_by_sha256(sha256)
            if existing is None:
                raise
            return existing
        return upload

