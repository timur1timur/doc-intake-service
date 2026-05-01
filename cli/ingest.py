import argparse
from app.database import SessionLocal
from app.repositories.ingestion_log_repository import IngestionLogRepository
from app.services.ingestion_service import IngestionService
from app.services.postgres_raw_store import PostgresRawStore


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest JSONL documents into the database.")
    parser.add_argument(
        "source", nargs="?", default="data", help="JSONL file or directory containing JSONL files."
    )
    args = parser.parse_args()

    with SessionLocal() as db:
        log_repo = IngestionLogRepository(db)
        raw_store = PostgresRawStore(db)
        raw_store.ensure_schema()
        run = IngestionService(db, log_repo=log_repo, raw_store=raw_store).ingest_source(args.source)
        db.commit()
        print(f"run_id={run.id}")
        print(f"status={run.status}")
        print(f"processed={run.records_processed}")
        print(f"inserted={run.records_inserted}")
        print(f"updated={run.records_updated}")
        print(f"skipped={run.records_skipped}")
        print(f"errors={run.errors_count}")
        print(f"duplicates={run.duplicates_found}")
        print(f"keywords={run.keywords_extracted}")
        print(f"log_path={run.log_path}")


if __name__ == "__main__":
    main()
