from app.models import StgDocument
from app.repositories.base_repository import BaseRepository



class StgDocumentRepository(BaseRepository):
    def add(
        self,
        *,
        raw_document_id: int,
        run_id: int,
        is_valid: bool,
        error: str | None,
        external_id: str | None,
        title: str | None,
        record_json: dict | None,
    ) -> None:
        self.db.add(
            StgDocument(
                raw_document_id=raw_document_id,
                run_id=run_id,
                is_valid=is_valid,
                error=error,
                external_id=external_id,
                title=title,
                record_json=record_json,
            )
        )
        self.db.flush()
