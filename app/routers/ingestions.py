import hashlib

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from app.dependencies import get_ingestion_service
from app.dependencies import get_ingestion_queue
from app.database import get_db
from app.schemas.ingestion import IngestionRequest, IngestionResponse
from app.schemas.ingestion import IngestionLogsResponse, IngestionLogItem
from app.services.ingestion_service import IngestionService
from app.services.ingestion_queue import IngestionQueue
from app.repositories.ingestion_log_repository import IngestionLogRepository
from app.repositories.ingestion_upload_repository import IngestionUploadRepository


router = APIRouter(prefix="/ingestions", tags=["ingestions"])


@router.post("", response_model=IngestionResponse)
async def create_ingestion(
    request: Request,
    service: IngestionService = Depends(get_ingestion_service),
    queue: IngestionQueue = Depends(get_ingestion_queue),
    db=Depends(get_db),
) -> IngestionResponse:
    content_type = (request.headers.get("content-type") or "").lower()
    if content_type.startswith("multipart/form-data"):
        form = await request.form()
        file = form.get("file")
        if file is None:
            raise HTTPException(status_code=422, detail="file is required for multipart request")

        h = hashlib.sha256()
        buf = bytearray()
        try:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                h.update(chunk)
                buf.extend(chunk)
        finally:
            await file.close()

        digest = h.hexdigest()
        upload_repo = IngestionUploadRepository(db)
        upload_repo.get_or_create(
            sha256=digest,
            content=bytes(buf),
            filename=getattr(file, "filename", None),
            content_type=getattr(file, "content_type", None),
        )
        db.commit()

        source = f"upload:{digest}"
    else:
        payload_data = None
        try:
            payload_data = await request.json()
        except Exception:
            payload_data = None
        payload = IngestionRequest.model_validate(payload_data or {})
        source = payload.file_path or payload.data_dir

    run, created = service.get_or_create_run(source)
    if not created:
        return IngestionResponse.model_validate(run, from_attributes=True)
    await queue.enqueue(run_id=run.id, source=source)
    return IngestionResponse.model_validate(run, from_attributes=True)


@router.get("/{run_id}/logs", response_model=IngestionLogsResponse)
def get_ingestion_logs(
    run_id: int,
    limit: int = Query(default=200, ge=1, le=2000),
    offset: int = Query(default=0, ge=0),
    db=Depends(get_db),
) -> IngestionLogsResponse:
    repo = IngestionLogRepository(db)
    items = repo.list_for_run(run_id=run_id, limit=limit, offset=offset)
    if not items:
        # If run exists but has no logs yet, return empty; otherwise 404.
        if service_run_exists(db, run_id):
            return IngestionLogsResponse(run_id=run_id, items=[])
        raise HTTPException(status_code=404, detail="ingestion run not found")
    return IngestionLogsResponse(
        run_id=run_id,
        items=[IngestionLogItem(created_at=i.created_at, level=i.level, message=i.message) for i in items],
    )


def service_run_exists(db, run_id: int) -> bool:
    # local helper to avoid extra repository surface
    from sqlalchemy import text

    return db.execute(text("SELECT 1 FROM ingestion_runs WHERE id = :id"), {"id": run_id}).first() is not None
