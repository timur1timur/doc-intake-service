import os
from arq.connections import RedisSettings
from app.arq_jobs import fanout_source_job, fanout_file_job, process_raw_document_job


def redis_settings() -> RedisSettings:
    return RedisSettings(
        host=os.getenv("REDIS_HOST", "localhost"),
        port=int(os.getenv("REDIS_PORT", "6379")),
        database=int(os.getenv("REDIS_DB", "0")),
    )


class WorkerSettings:
    functions = [fanout_source_job, fanout_file_job, process_raw_document_job]
    redis_settings = redis_settings()
    job_timeout = 60 * 60
    keep_result = 0
    max_jobs = 4
