from sqlalchemy import select
from app.models import IngestionLog
from app.repositories.base_repository import BaseRepository


class IngestionLogRepository(BaseRepository):

    def log(self, *, run_id: int, level: str, message: str) -> None:
        self.db.add(IngestionLog(run_id=run_id, level=level, message=message))
        self.db.flush()

    def list_for_run(self, *, run_id: int, limit: int = 200, offset: int = 0) -> list[IngestionLog]:
        return list(
            self.db.scalars(
                select(IngestionLog)
                .where(IngestionLog.run_id == run_id)
                .order_by(IngestionLog.created_at.asc(), IngestionLog.id.asc())
                .limit(limit)
                .offset(offset)
            ).all()
        )
