from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI

from app.database import SessionLocal, create_db
from app.services.startup_service import StartupService


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    create_db()
    with SessionLocal() as db:
        await StartupService(db).auto_ingest_if_empty()
    yield

