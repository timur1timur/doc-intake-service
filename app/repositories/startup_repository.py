from sqlalchemy import func, select

from app.models import Document
from app.repositories.base_repository import BaseRepository


class StartupRepository(BaseRepository):
    def documents_count(self) -> int:
        value = self.db.scalar(select(func.count()).select_from(Document))
        return int(value or 0)

