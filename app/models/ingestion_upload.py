from datetime import datetime
from sqlalchemy import DateTime, Integer, LargeBinary, String, UniqueConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.ingestion_run import utc_now


class IngestionUpload(Base):
    __tablename__ = "ingestion_uploads"
    __table_args__ = (
        UniqueConstraint("sha256", name="uq_ingestion_uploads_sha256"),
        Index("ix_ingestion_uploads_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    filename: Mapped[str | None] = mapped_column(String(500))
    content_type: Mapped[str | None] = mapped_column(String(200))
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    content: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
