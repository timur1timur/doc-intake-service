from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Query

from app.dependencies import get_document_service
from app.models.enums import DocumentStatus
from app.schemas.document import DocumentDetail, DocumentPage
from app.services.document_service import DocumentService

router = APIRouter(prefix="/documents", tags=["documents"])


@router.get("", response_model=DocumentPage)
def list_documents(
    start_date: date | None = None,
    end_date: date | None = None,
    tag: str | None = None,
    organization: str | None = None,
    status: DocumentStatus | None = None,
    search: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    service: DocumentService = Depends(get_document_service),
) -> DocumentPage:
    return service.get_page(
        limit=limit,
        offset=offset,
        start_date=start_date,
        end_date=end_date,
        tag=tag,
        organization=organization,
        status=status,
        search=search,
    )


@router.get("/{document_id}", response_model=DocumentDetail)
def retrieve_document(
    document_id: int,
    service: DocumentService = Depends(get_document_service),
) -> DocumentDetail:
    document = service.get_detail(document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="document not found")
    return document
