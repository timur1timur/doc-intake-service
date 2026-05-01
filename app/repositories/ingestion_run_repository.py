from app.models import IngestionError, IngestionRun
from app.repositories.base_repository import BaseRepository



class IngestionRunRepository(BaseRepository):

    def add_error(
        self,
        run: IngestionRun,
        *,
        raw_document_id: int | None,
        source_file: str,
        line_number: int | None,
        message: str,
        raw_record: str | None,
    ) -> None:
        run.errors_count += 1
        run.records_skipped += 1
        self.db.add(
            IngestionError(
                run=run,
                raw_document_id=raw_document_id,
                source_file=source_file,
                line_number=line_number,
                message=message,
                raw_record=raw_record[:2000] if raw_record else None,
            )
        )
