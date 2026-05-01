from datetime import date
from sqlalchemy import Boolean, Column, Date, Enum, Float, ForeignKey, Integer, String, Table, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.enums import DocumentStatus


document_authors = Table(
    "document_authors",
    Base.metadata,
    Column("document_id", ForeignKey("documents.id"), primary_key=True),
    Column("author_id", ForeignKey("authors.id"), primary_key=True),
)

document_organizations = Table(
    "document_organizations",
    Base.metadata,
    Column("document_id", ForeignKey("documents.id"), primary_key=True),
    Column("organization_id", ForeignKey("organizations.id"), primary_key=True),
)

document_tags = Table(
    "document_tags",
    Base.metadata,
    Column("document_id", ForeignKey("documents.id"), primary_key=True),
    Column("tag_id", ForeignKey("tags.id"), primary_key=True),
)


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (UniqueConstraint("source_file", "external_id", name="uq_document_source_external"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    external_id: Mapped[str] = mapped_column(String(255), index=True)
    source_file: Mapped[str] = mapped_column(String(500), index=True)
    source_name: Mapped[str | None] = mapped_column(String(255))
    title: Mapped[str] = mapped_column(String(500), index=True)
    abstract: Mapped[str | None] = mapped_column(Text)
    body: Mapped[str | None] = mapped_column(Text)
    status: Mapped[DocumentStatus] = mapped_column(
        Enum(DocumentStatus, name="document_status", native_enum=True),
        index=True,
        default=DocumentStatus.unknown,
    )
    language: Mapped[str | None] = mapped_column(String(50))
    document_type: Mapped[str | None] = mapped_column(String(100))
    region: Mapped[str | None] = mapped_column(String(100))
    url: Mapped[str | None] = mapped_column(String(1000))
    doi: Mapped[str | None] = mapped_column(String(255))
    citation_count: Mapped[int | None] = mapped_column(Integer)
    relevance_score: Mapped[float | None] = mapped_column(Float)
    word_count: Mapped[int | None] = mapped_column(Integer)
    page_count: Mapped[int | None] = mapped_column(Integer)
    version: Mapped[str | None] = mapped_column(String(50))
    open_access: Mapped[bool | None] = mapped_column(Boolean)
    peer_reviewed: Mapped[bool | None] = mapped_column(Boolean)
    published_at: Mapped[date | None] = mapped_column(Date, index=True)
    updated_at: Mapped[date | None] = mapped_column(Date)
    content_hash: Mapped[str] = mapped_column(String(64), index=True)
    duplicate_of_id: Mapped[int | None] = mapped_column(ForeignKey("documents.id"))
    keywords: Mapped[str | None] = mapped_column(Text)
    quality_score: Mapped[float] = mapped_column(Float, default=0.0)

    duplicate_of: Mapped["Document | None"] = relationship(remote_side=[id])
    authors: Mapped[list["Author"]] = relationship(secondary="document_authors", back_populates="documents")
    organizations: Mapped[list["Organization"]] = relationship(
        secondary="document_organizations",
        back_populates="documents",
    )
    tags: Mapped[list["Tag"]] = relationship(secondary="document_tags", back_populates="documents")

