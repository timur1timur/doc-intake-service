from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models import Organization
from app.repositories.base_repository import BaseRepository



class OrganizationRepository(BaseRepository):

    def get_or_create(self, name: str) -> Organization | None | Any:
        organization = self.db.scalar(select(Organization).where(Organization.name == name))
        if organization:
            return organization
        organization = Organization(name=name)
        self.db.add(organization)
        try:
            self.db.flush()
            return organization
        except IntegrityError:
            self.db.rollback()
            existing = self.db.scalar(select(Organization).where(Organization.name == name))
            if existing is None:
                raise
            return existing
