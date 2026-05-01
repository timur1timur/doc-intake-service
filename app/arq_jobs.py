from app.services.arq_ingestion_service import ArqIngestionService


_svc = ArqIngestionService()


async def fanout_source_job(ctx: dict, run_id: int, source: str) -> None:
    await _svc.fanout_source_job(ctx, run_id, source)


async def fanout_file_job(ctx: dict, run_id: int, file_path: str) -> None:
    await _svc.fanout_file_job(ctx, run_id, file_path)


async def process_raw_document_job(ctx: dict, run_id: int, raw_document_id: int) -> None:
    await _svc.process_raw_document_job(ctx, run_id, raw_document_id)
