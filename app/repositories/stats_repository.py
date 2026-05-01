from sqlalchemy import func, select

from app.models import Author, Document, IngestionRun, Organization, Tag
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
