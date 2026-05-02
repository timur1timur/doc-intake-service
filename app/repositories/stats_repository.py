from sqlalchemy import func, select

from app.models import Author, Document, IngestionRun, Organization, Tag
from app.models.ingestion_run import IngestionError
from app.models.raw_document import RawDocument
from app.models.stg_document import StgDocument
from app.repositories.base_repository import BaseRepository



class StatsRepository(BaseRepository):
    def by_status(self) -> list[tuple[str | None, int]]:
        return self.db.execute(
            select(Document.status, func.count(Document.id))
            .group_by(Document.status)
            .order_by(func.count(Document.id).desc())
        ).all()

    def by_tag(self) -> list[tuple[str | None, int]]:
        return self.db.execute(
            select(Tag.name, func.count(Document.id))
            .join(Tag.documents)
            .group_by(Tag.name)
            .order_by(func.count(Document.id).desc())
            .limit(20)
        ).all()

    def by_organization(self) -> list[tuple[str | None, int]]:
        return self.db.execute(
            select(Organization.name, func.count(Document.id))
            .join(Organization.documents)
            .group_by(Organization.name)
            .order_by(func.count(Document.id).desc())
            .limit(20)
        ).all()

    def document_count(self) -> int:
        return self.db.scalar(select(func.count(Document.id))) or 0

    def author_count(self) -> int:
        return self.db.scalar(select(func.count(Author.id))) or 0

    def organization_count(self) -> int:
        return self.db.scalar(select(func.count(Organization.id))) or 0

    def tag_count(self) -> int:
        return self.db.scalar(select(func.count(Tag.id))) or 0

    def duplicate_document_count(self) -> int:
        return self.db.scalar(select(func.count(Document.id)).where(Document.duplicate_of_id.is_not(None))) or 0

    def ingestion_run_count(self) -> int:
        return self.db.scalar(select(func.count(IngestionRun.id))) or 0

    def keyword_values(self) -> list[str | None]:
        return list(self.db.scalars(select(Document.keywords)).all())

    def clean_inserted_total(self) -> int:
        value = self.db.scalar(select(func.coalesce(func.sum(IngestionRun.records_inserted), 0)))
        return int(value or 0)

    def clean_updated_total(self) -> int:
        value = self.db.scalar(select(func.coalesce(func.sum(IngestionRun.records_updated), 0)))
        return int(value or 0)

    def raw_record_count(self) -> int:
        return self.db.scalar(select(func.count(RawDocument.id))) or 0

    def stg_valid_count(self) -> int:
        return self.db.scalar(select(func.count(StgDocument.id)).where(StgDocument.is_valid.is_(True))) or 0

    def stg_invalid_count(self) -> int:
        return self.db.scalar(select(func.count(StgDocument.id)).where(StgDocument.is_valid.is_(False))) or 0

    def ingestion_error_count(self) -> int:
        return self.db.scalar(select(func.count(IngestionError.id))) or 0

    def top_ingestion_errors(self, *, limit: int = 20) -> list[tuple[str | None, int]]:
        return self.db.execute(
            select(IngestionError.message, func.count(IngestionError.id))
            .group_by(IngestionError.message)
            .order_by(func.count(IngestionError.id).desc())
            .limit(limit)
        ).all()

    def top_validation_errors(self, *, limit: int = 20) -> list[tuple[str | None, int]]:
        # stg_documents.error is typically the validation/parse error for skipped records
        return self.db.execute(
            select(StgDocument.error, func.count(StgDocument.id))
            .where(StgDocument.is_valid.is_(False), StgDocument.error.is_not(None))
            .group_by(StgDocument.error)
            .order_by(func.count(StgDocument.id).desc())
            .limit(limit)
        ).all()
