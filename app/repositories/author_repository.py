from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from app.models import Author
from app.repositories.base_repository import BaseRepository



class AuthorRepository(BaseRepository):

    def get_or_create(self, name: str) -> Author | None | Any:
        author = self.db.scalar(select(Author).where(Author.name == name))
        if author:
            return author
        author = Author(name=name)
        self.db.add(author)
        try:
            self.db.flush()
            return author
        except IntegrityError:
            self.db.rollback()
            existing = self.db.scalar(select(Author).where(Author.name == name))
            if existing is None:
                raise
            return existing
