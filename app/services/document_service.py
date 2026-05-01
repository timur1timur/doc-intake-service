from datetime import date

from app.models import Document
from app.models.enums import DocumentStatus
from app.repositories.document_repository import DocumentRepository
from app.schemas.document import DocumentDetail, DocumentListItem, DocumentPage, RelatedName



class DocumentService:
    def __init__(self, repository: DocumentRepository) -> None:
        self.repository = repository

    @staticmethod
    def _keywords(value: str | None) -> list[str]:
        return [item for item in (value or "").split(",") if item]

    @classmethod
    def _to_list_item(cls, document: Document) -> DocumentListItem:
        return DocumentListItem(
            id=document.id,
            external_id=document.external_id,
            source_file=document.source_file,
            title=document.title,
            status=document.status,
            published_at=document.published_at,
            document_type=document.document_type,
            region=document.region,
            keywords=cls._keywords(document.keywords),
            quality_score=document.quality_score,
            duplicate_of_id=document.duplicate_of_id,
        )

    @classmethod
    def _to_detail(cls, document: Document) -> DocumentDetail:
        item = cls._to_list_item(document).model_dump()
        return DocumentDetail(
            **item,
            abstract=document.abstract,
            body=document.body,
            source_name=document.source_name,
            language=document.language,
            url=document.url,
            doi=document.doi,
            citation_count=document.citation_count,
            relevance_score=document.relevance_score,
            word_count=document.word_count,
            page_count=document.page_count,
            version=document.version,
            open_access=document.open_access,
            peer_reviewed=document.peer_reviewed,
            updated_at=document.updated_at,
            authors=[RelatedName.model_validate(author) for author in document.authors],
            organizations=[RelatedName.model_validate(org) for org in document.organizations],
            tags=[RelatedName.model_validate(tag) for tag in document.tags],
        )

    def get_detail(self, document_id: int) -> DocumentDetail | None:
        document = self.repository.get(document_id)
        return self._to_detail(document) if document else None

    def get_page(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        start_date: date | None = None,
        end_date: date | None = None,
        tag: str | None = None,
        organization: str | None = None,
        status: DocumentStatus | None = None,
        search: str | None = None,
    ) -> DocumentPage:
        total, items = self.repository.list(
            limit=limit,
            offset=offset,
            start_date=start_date,
            end_date=end_date,
            tag=tag,
            organization=organization,
            status=status,
            search=search,
        )
        return DocumentPage(
            total=total, limit=limit, offset=offset, items=[self._to_list_item(item) for item in items]
        )
