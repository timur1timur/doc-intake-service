from __future__ import annotations

import io
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Awaitable, Callable

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal, create_db
from app.models import IngestionLog, IngestionRun, RawDocument
from app.models.ingestion_upload import IngestionUpload
from app.models.ingestion_run import IngestionError
from app.repositories.ingestion_log_repository import IngestionLogRepository
from app.services.ingestion_service import IngestionService, _input_files, _resolve_source


class ArqIngestionService:
    def _utc_now(self) -> datetime:
        return datetime.now(UTC).replace(tzinfo=None)

    async def _enqueue(self, ctx: dict[str, Any], name: str, *args: Any) -> None:
        if ctx.get("inline"):
            fn_map: dict[str, Callable[..., Awaitable[None]]] = {
                "fanout_file_job": self.fanout_file_job,
                "process_raw_document_job": self.process_raw_document_job,
            }
            await fn_map[name]({"inline": True}, *args)
            return

        redis = ctx.get("redis")
        if redis is None:
            raise RuntimeError("ARQ context missing redis")
        await redis.enqueue_job(name, *args)

    def _log(self, db, *, run_id: int, level: str, message: str) -> None:
        db.add(IngestionLog(run_id=run_id, level=level, message=message))

    def _bump_run(self, db, *, run_id: int, **deltas: int) -> None:
        values = {}
        for k, v in deltas.items():
            if v:
                values[k] = getattr(IngestionRun, k) + int(v)
        if not values:
            return
        db.execute(update(IngestionRun).where(IngestionRun.id == run_id).values(**values))

    def _maybe_finalize(self, db, *, run_id: int) -> None:
        run = db.scalar(select(IngestionRun).where(IngestionRun.id == run_id))
        if run is None or run.ended_at is not None:
            return
        if run.files_total == 0:
            return
        if run.files_fanned_out < run.files_total:
            return
        if run.raw_records_done < run.raw_records_total:
            return

        status = "completed" if run.errors_count == 0 else "completed_with_errors"
        db.execute(
            update(IngestionRun)
            .where(IngestionRun.id == run_id, IngestionRun.ended_at.is_(None))
            .values(status=status, ended_at=self._utc_now())
        )
        self._log(
            db,
            run_id=run_id,
            level="info",
            message=(
                "ingestion end "
                f"status={status} processed={run.records_processed} inserted={run.records_inserted} "
                f"updated={run.records_updated} skipped={run.records_skipped} errors={run.errors_count} "
                f"duplicates={run.duplicates_found} keywords={run.keywords_extracted}"
            ),
        )

    async def fanout_source_job(self, ctx: dict[str, Any], run_id: int, source: str) -> None:
        create_db()
        if source.startswith("upload:"):
            resolved_source = source
            files = [source]
        else:
            resolved_source = _resolve_source(source)
            files = [p.resolve() for p in _input_files(resolved_source)]

        with SessionLocal() as db:
            run = db.get(IngestionRun, run_id)
            if run is None:
                return
            run.source = resolved_source
            run.status = "running"
            run.started_at = run.started_at or self._utc_now()
            run.files_total = len(files)
            run.files_fanned_out = 0
            run.raw_records_total = 0
            run.raw_records_done = 0
            db.commit()

            self._log(db, run_id=run_id, level="info", message=f"ingestion start source={resolved_source} files={len(files)}")
            db.commit()

            if not files:
                db.add(
                    IngestionError(
                        run_id=run_id,
                        raw_document_id=None,
                        source_file=resolved_source,
                        line_number=None,
                        message="no JSONL files found",
                        raw_record=None,
                    )
                )
                self._bump_run(db, run_id=run_id, errors_count=1, records_skipped=1)
                db.execute(
                    update(IngestionRun).where(IngestionRun.id == run_id).values(status="failed", ended_at=self._utc_now())
                )
                self._log(db, run_id=run_id, level="error", message="ingestion failed: no JSONL files found")
                db.commit()
                return

        for file_path in files:
            await self._enqueue(ctx, "fanout_file_job", run_id, str(file_path))

    async def fanout_file_job(self, ctx: dict[str, Any], run_id: int, file_path: str) -> None:
        create_db()
        if file_path.startswith("upload:"):
            sha256 = file_path.split(":", 1)[1]
            with SessionLocal() as db:
                run = db.get(IngestionRun, run_id)
                if run is None:
                    return

                upload = db.scalar(select(IngestionUpload).where(IngestionUpload.sha256 == sha256))
                if upload is None:
                    db.add(
                        IngestionError(
                            run_id=run_id,
                            raw_document_id=None,
                            source_file=file_path,
                            line_number=None,
                            message="upload not found",
                            raw_record=None,
                        )
                    )
                    self._bump_run(db, run_id=run_id, errors_count=1, records_skipped=1)
                    self._log(db, run_id=run_id, level="error", message=f"missing upload sha256={sha256}")
                    self._bump_run(db, run_id=run_id, files_fanned_out=1)
                    db.commit()
                    self._maybe_finalize(db, run_id=run_id)
                    db.commit()
                    return

                source_name = file_path
                if upload.filename:
                    source_name = f"{file_path}:{upload.filename}"

                self._log(db, run_id=run_id, level="info", message=f"fanout upload sha256={sha256} bytes={upload.size_bytes}")
                db.commit()

                batch: list[RawDocument] = []

                def flush_batch() -> list[int]:
                    nonlocal batch
                    if not batch:
                        return []
                    db.add_all(batch)
                    try:
                        db.flush()
                    except IntegrityError:
                        db.rollback()
                        ids: list[int] = []
                        for raw in batch:
                            db.add(raw)
                            try:
                                db.flush()
                                ids.append(int(raw.id))
                            except IntegrityError:
                                db.rollback()
                                existing_id = db.scalar(
                                    select(RawDocument.id).where(
                                        RawDocument.run_id == run_id,
                                        RawDocument.source_file == raw.source_file,
                                        RawDocument.line_number == raw.line_number,
                                    )
                                )
                                if existing_id is not None:
                                    ids.append(int(existing_id))
                        batch = []
                        return ids
                    ids = [int(r.id) for r in batch]
                    batch = []
                    return ids

                line_number = 0
                handle = io.BytesIO(upload.content)
                for raw_line in handle:
                    line_number += 1
                    try:
                        raw_json = raw_line.decode("utf-8").strip()
                    except UnicodeDecodeError as exc:
                        db.add(
                            IngestionError(
                                run_id=run_id,
                                raw_document_id=None,
                                source_file=source_name,
                                line_number=line_number,
                                message=f"upload decode error: {exc}",
                                raw_record=None,
                            )
                        )
                        self._bump_run(db, run_id=run_id, errors_count=1, records_skipped=1)
                        continue
                    if not raw_json:
                        continue
                    batch.append(
                        RawDocument(
                            run_id=run_id,
                            source_file=source_name,
                            line_number=line_number,
                            raw_json=raw_json,
                        )
                    )
                    if len(batch) >= 500:
                        raw_ids = flush_batch()
                        self._bump_run(db, run_id=run_id, raw_records_total=len(raw_ids))
                        db.commit()
                        for rid in raw_ids:
                            await self._enqueue(ctx, "process_raw_document_job", run_id, rid)

                raw_ids = flush_batch()
                if raw_ids:
                    self._bump_run(db, run_id=run_id, raw_records_total=len(raw_ids))
                    db.commit()
                    for rid in raw_ids:
                        await self._enqueue(ctx, "process_raw_document_job", run_id, rid)

                self._bump_run(db, run_id=run_id, files_fanned_out=1)
                self._log(db, run_id=run_id, level="info", message=f"fanout complete upload sha256={sha256}")
                db.commit()
                self._maybe_finalize(db, run_id=run_id)
                db.commit()
                return

        path = Path(file_path).resolve()

        with SessionLocal() as db:
            run = db.get(IngestionRun, run_id)
            if run is None:
                return

            if not path.exists():
                db.add(
                    IngestionError(
                        run_id=run_id,
                        raw_document_id=None,
                        source_file=str(path),
                        line_number=None,
                        message="file does not exist",
                        raw_record=None,
                    )
                )
                self._bump_run(db, run_id=run_id, errors_count=1, records_skipped=1)
                self._log(db, run_id=run_id, level="error", message=f"missing file={path}")
                self._bump_run(db, run_id=run_id, files_fanned_out=1)
                db.commit()
                self._maybe_finalize(db, run_id=run_id)
                db.commit()
                return

            self._log(db, run_id=run_id, level="info", message=f"fanout file={path}")
            db.commit()

            batch: list[RawDocument] = []

            def flush_batch() -> list[int]:
                nonlocal batch
                if not batch:
                    return []
                db.add_all(batch)
                try:
                    db.flush()
                except IntegrityError:
                    db.rollback()
                    ids: list[int] = []
                    for raw in batch:
                        db.add(raw)
                        try:
                            db.flush()
                            ids.append(int(raw.id))
                        except IntegrityError:
                            db.rollback()
                            existing_id = db.scalar(
                                select(RawDocument.id).where(
                                    RawDocument.run_id == run_id,
                                    RawDocument.source_file == raw.source_file,
                                    RawDocument.line_number == raw.line_number,
                                )
                            )
                            if existing_id is not None:
                                ids.append(int(existing_id))
                    batch = []
                    return ids
                ids = [int(r.id) for r in batch]
                batch = []
                return ids

            line_number = 0
            with path.open(encoding="utf-8") as handle:
                for line in handle:
                    line_number += 1
                    raw_json = line.strip()
                    if not raw_json:
                        continue
                    batch.append(
                        RawDocument(
                            run_id=run_id,
                            source_file=str(path),
                            line_number=line_number,
                            raw_json=raw_json,
                        )
                    )
                    if len(batch) >= 500:
                        raw_ids = flush_batch()
                        self._bump_run(db, run_id=run_id, raw_records_total=len(raw_ids))
                        db.commit()
                        for rid in raw_ids:
                            await self._enqueue(ctx, "process_raw_document_job", run_id, rid)

                raw_ids = flush_batch()
                if raw_ids:
                    self._bump_run(db, run_id=run_id, raw_records_total=len(raw_ids))
                    db.commit()
                    for rid in raw_ids:
                        await self._enqueue(ctx, "process_raw_document_job", run_id, rid)

            self._bump_run(db, run_id=run_id, files_fanned_out=1)
            self._log(db, run_id=run_id, level="info", message=f"fanout complete file={path}")
            db.commit()
            self._maybe_finalize(db, run_id=run_id)
            db.commit()

    async def process_raw_document_job(self, ctx: dict[str, Any], run_id: int, raw_document_id: int) -> None:
        create_db()
        with SessionLocal() as db:
            raw = db.get(RawDocument, raw_document_id)
            if raw is None:
                self._bump_run(db, run_id=run_id, raw_records_done=1)
                db.commit()
                self._maybe_finalize(db, run_id=run_id)
                db.commit()
                return

            service = IngestionService(db, log_repo=IngestionLogRepository(db))
            deltas = service.process_raw_document(run_id=run_id, raw=raw)
            deltas["raw_records_done"] = deltas.get("raw_records_done", 0) + 1
            self._bump_run(db, run_id=run_id, **deltas)
            db.commit()
            self._maybe_finalize(db, run_id=run_id)
            db.commit()
