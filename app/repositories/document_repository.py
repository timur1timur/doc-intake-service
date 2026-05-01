from datetime import date
from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import joinedload

from app.models import Document, Organization, Tag
from app.models.enums import DocumentStatus
from app.repositories.base_repository import BaseRepository



class DocumentRepository(BaseRepository):
    def document_query(
        self,
        start_date: date | None = None,
        end_date: date | None = None,
        tag: str | None = None,
        organization: str | None = None,
        status: DocumentStatus | None = None,
        search: str | None = None,
    ) -> Select[tuple[Document]]:
        stmt = select(Document).distinct()
        if tag:
            stmt = stmt.join(Document.tags).where(func.lower(Tag.name) == tag.lower())
        if organization:
            stmt = stmt.join(Document.organizations).where(func.lower(Organization.name) == organization.lower())
        if status:
            stmt = stmt.where(Document.status == status)
        if start_date:
            stmt = stmt.where(Document.published_at >= start_date)
        if end_date:
            stmt = stmt.where(Document.published_at <= end_date)
        if search:
            if self.db.bind and self.db.bind.dialect.name == "postgresql":
                pattern = f"%{search}%"
                stmt = stmt.where(or_(Document.title.ilike(pattern), Document.body.ilike(pattern)))
            else:
                pattern = f"%{search.lower()}%"
                stmt = stmt.where(or_(func.lower(Document.title).like(pattern), func.lower(Document.body).like(pattern)))
        return stmt

    def get(self, document_id: int) -> Document | None:
        return self.db.scalar(
            select(Document)
            .where(Document.id == document_id)
            .options(
                joinedload(Document.authors),
                joinedload(Document.organizations),
                joinedload(Document.tags),
            )
        )

    def get_by_id(self, document_id: int) -> type[Document] | None:
        return self.db.get(Document, document_id)

    def find_by_source_external(self, source_file: str, external_id: str) -> Document | None:
        return self.db.scalar(
            select(Document).where(Document.source_file == source_file, Document.external_id == external_id)
        )

    def find_original_by_hash(self, digest: str) -> Document | None:
        return self.db.scalar(
            select(Document)
            .where(Document.content_hash == digest, Document.duplicate_of_id.is_(None))
            .order_by(Document.id.asc())
            .limit(1)
        )

    def list(self, *, limit: int, offset: int, **filters: object) -> tuple[int, list[Document]]:
        base = self.document_query(**filters)
        total = self.db.scalar(select(func.count()).select_from(base.subquery())) or 0
        items = self.db.scalars(
            base.order_by(
                Document.published_at.desc().nullslast(),
                Document.id.asc()).limit(limit).offset(offset)
        ).all()
        return total, list(items)
