from fastapi import Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.repositories import StatsRepository
from app.repositories.document_repository import DocumentRepository
from app.services.document_service import DocumentService
from app.services.ingestion_service import IngestionService
from app.services.ingestion_queue import IngestionQueue, get_ingestion_queue as _get_ingestion_queue
from app.services.stats_service import StatsService


def get_document_service(db: Session = Depends(get_db)) -> DocumentService:
    return DocumentService(DocumentRepository(db))


def get_ingestion_service(db: Session = Depends(get_db)) -> IngestionService:
    return IngestionService(db)

def get_ingestion_queue() -> IngestionQueue:
    return _get_ingestion_queue()


def get_stats_service(db: Session = Depends(get_db)) -> StatsService:
    return StatsService(StatsRepository(db))
