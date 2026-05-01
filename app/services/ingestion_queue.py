from __future__ import annotations

import os
from typing import Protocol
from arq.connections import RedisSettings
from arq import create_pool
from arq.connections import ArqRedis
from app.arq_jobs import fanout_source_job


class IngestionQueue(Protocol):
    async def enqueue(self, *, run_id: int, source: str) -> None: ...


def _redis_settings() -> RedisSettings:
    return RedisSettings(
        host=os.getenv("REDIS_HOST", "localhost"),
        port=int(os.getenv("REDIS_PORT", "6379")),
        database=int(os.getenv("REDIS_DB", "0")),
    )


class ArqIngestionQueue:
    def __init__(self) -> None:
        self._pool: ArqRedis | None = None

    async def _pool_or_connect(self) -> ArqRedis:
        if self._pool is None:
            self._pool = await create_pool(_redis_settings())
        return self._pool

    async def enqueue(self, *, run_id: int, source: str) -> None:
        pool = await self._pool_or_connect()
        await pool.enqueue_job("fanout_source_job", run_id, source)


class InlineIngestionQueue:
    async def enqueue(self, *, run_id: int, source: str) -> None:
        await fanout_source_job({"inline": True}, run_id, source)


def get_ingestion_queue() -> IngestionQueue:
    if os.getenv("INGESTIONS_INLINE", "").lower() in {"1", "true", "yes"}:
        return InlineIngestionQueue()
    return ArqIngestionQueue()
