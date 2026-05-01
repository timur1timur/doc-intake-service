from datetime import datetime
from pydantic import BaseModel


class IngestionRequest(BaseModel):
    data_dir: str = "data/"
    file_path: str | None = None


class IngestionResponse(BaseModel):
    id: int
    source: str
    status: str
    started_at: datetime
    ended_at: datetime | None
    records_processed: int
    records_inserted: int
    records_updated: int
    records_skipped: int
    errors_count: int
    duplicates_found: int
    keywords_extracted: int
    log_path: str | None


class IngestionLogItem(BaseModel):
    created_at: datetime
    level: str
    message: str


class IngestionLogsResponse(BaseModel):
    run_id: int
    items: list[IngestionLogItem]
