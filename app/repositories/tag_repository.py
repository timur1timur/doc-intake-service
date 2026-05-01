from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from app.models import Tag
from app.repositories.base_repository import BaseRepository



class TagRepository(BaseRepository):
    def get_or_create(self, name: str) -> Tag | None | Any:
        tag = self.db.scalar(select(Tag).where(Tag.name == name))
        if tag:
            return tag
        tag = Tag(name=name)
        self.db.add(tag)
        try:
            self.db.flush()
            return tag
        except IntegrityError:
            self.db.rollback()
            existing = self.db.scalar(select(Tag).where(Tag.name == name))
            if existing is None:
                raise
            return existing
