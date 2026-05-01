from app.database import SessionLocal
from app.services.ingestion_service import IngestionService


def test_ingestion_tracks_counts_and_duplicates(fixture_path: str) -> None:
    with SessionLocal() as db:
        run = IngestionService(db).ingest_source(fixture_path)

    assert run.records_processed == 3
    assert run.records_inserted == 2
    assert run.records_skipped == 1
    assert run.errors_count == 1
    assert run.duplicates_found == 1
    assert run.keywords_extracted > 0
