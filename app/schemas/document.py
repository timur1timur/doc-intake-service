from datetime import date
from pydantic import BaseModel, ConfigDict
from app.models.enums import DocumentStatus


class RelatedName(BaseModel):
    id: int
    name: str

    model_config = ConfigDict(from_attributes=True)


class DocumentListItem(BaseModel):
    id: int
    external_id: str
    source_file: str
    title: str
    status: DocumentStatus
    published_at: date | None
    document_type: str | None
    region: str | None
    keywords: list[str]
    quality_score: float
    duplicate_of_id: int | None


class DocumentDetail(DocumentListItem):
    abstract: str | None
    body: str | None
    source_name: str | None
    language: str | None
    url: str | None
    doi: str | None
    citation_count: int | None
    relevance_score: float | None
    word_count: int | None
    page_count: int | None
    version: str | None
    open_access: bool | None
    peer_reviewed: bool | None
    updated_at: date | None
    authors: list[RelatedName]
    organizations: list[RelatedName]
    tags: list[RelatedName]


class DocumentPage(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[DocumentListItem]
