from pydantic import BaseModel


class CountItem(BaseModel):
    name: str
    count: int


class IngestionQualityStats(BaseModel):
    raw_records: int
    stg_valid: int
    stg_invalid: int
    clean_inserted: int
    clean_updated: int
    ingestion_errors: int
    top_ingestion_errors: list[CountItem]


class StatsResponse(BaseModel):
    documents: int
    authors: int
    organizations: int
    tags: int
    duplicate_documents: int
    ingestion_runs: int
    by_status: list[CountItem]
    by_tag: list[CountItem]
    by_organization: list[CountItem]
    top_keywords: list[CountItem]
    ingestion_quality: IngestionQualityStats
