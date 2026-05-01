from __future__ import annotations

from app.config import get_settings
from app.database import engine
from app.repositories.ingestion_log_repository import IngestionLogRepository
from app.repositories.startup_repository import StartupRepository
from app.services.ingestion_queue import IngestionQueue, get_ingestion_queue
from app.services.ingestion_service import IngestionService


class StartupService:
    def __init__(
        self,
        db,
        *,
        startup_repo: StartupRepository | None = None,
        ingestion_service: IngestionService | None = None,
        queue: IngestionQueue | None = None,
        log_repo: IngestionLogRepository | None = None,
    ) -> None:
        self.db = db
        self.settings = get_settings()
        self.startup_repo = startup_repo or StartupRepository(db)
        self.log_repo = log_repo or IngestionLogRepository(db)
        self.ingestion_service = ingestion_service or IngestionService(db, log_repo=self.log_repo)
        self.queue = queue or get_ingestion_queue()

    async def auto_ingest_if_empty(self) -> None:
        # In sqlite tests we don't want side effects.
        if engine.dialect.name == "sqlite":
            return
        if not self.settings.auto_ingest_on_startup:
            return

        if self.startup_repo.documents_count() != 0:
            return

        run, created = self.ingestion_service.get_or_create_run("data")
        if not created:
            return

        self.ingestion_service.repo.log(
            run_id=run.id,
            level="info",
            message="auto-ingest scheduled on startup (db empty)",
        )
        self.db.commit()

        try:
            await self.queue.enqueue(run_id=run.id, source="data")
        except Exception as exc:
            self.ingestion_service.repo.log(
                run_id=run.id,
                level="error",
                message=f"auto-ingest enqueue failed: {exc}",
            )
            self.db.commit()

