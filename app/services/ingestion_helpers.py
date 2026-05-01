from __future__ import annotations

import hashlib
import os
from datetime import date
from pathlib import Path
from typing import Any

from app.config import get_settings
from app.models.enums import DocumentStatus
from app.services.dedup_service import content_hash
from app.services.keyword_service import extract_keywords
from app.services.scoring_service import calculate_quality_score


class IngestionHelpers:
    def input_files(self, source: str) -> list[Path]:
        path = Path(source)
        if path.is_dir():
            return sorted(path.glob("*.jsonl"))
        return [path]

    def resolve_source(self, source: str) -> str:
        """
        Normalize a user-provided source into an absolute path.

        - If source is exactly "data", use Settings.data_dir.
        - Always expand user/env vars and resolve to an absolute path.
        """
        settings = get_settings()

        if source == "data":
            return str(Path(settings.data_dir).expanduser().resolve())

        raw = Path(os.path.expandvars(source)).expanduser()

        if raw.is_absolute():
            return str(raw.resolve())

        cwd_candidate = (Path.cwd() / raw)
        if cwd_candidate.exists():
            return str(cwd_candidate.resolve())

        data_candidate = (Path(settings.data_dir) / raw)
        if data_candidate.exists():
            return str(data_candidate.resolve())

        return str(cwd_candidate.resolve())

    def source_fingerprint(self, source: str) -> str:
        """
        Compute an idempotency fingerprint based on the input *data*.
        For directories: fingerprint is based on the multiset of file content hashes,
        independent of filenames and order.
        """
        files = self.input_files(source)
        file_digests: list[bytes] = []
        for file_path in files:
            h = hashlib.sha256()
            with file_path.open("rb") as f:
                for chunk in iter(lambda: f.read(1024 * 1024), b""):
                    h.update(chunk)
            file_digests.append(h.digest())
        file_digests.sort()
        root = hashlib.sha256()
        for d in file_digests:
            root.update(d)
        return root.hexdigest()

    def clean_text(self, value: Any) -> str | None:
        if value is None:
            return None
        text = str(value).strip()
        return text or None

    def parse_date(self, value: Any) -> date | None:
        text = self.clean_text(value)
        if not text:
            return None
        try:
            return date.fromisoformat(text[:10])
        except ValueError:
            return None

    def parse_int(self, value: Any) -> int | None:
        if value in (None, ""):
            return None
        try:
            return int(float(value))
        except (TypeError, ValueError):
            return None

    def parse_float(self, value: Any) -> float | None:
        if value in (None, ""):
            return None
        try:
            number = float(value)
        except (TypeError, ValueError):
            return None
        if number > 1:
            number = number / 5 if number <= 5 else 1
        return round(max(number, 0), 4)

    def parse_bool(self, value: Any) -> bool | None:
        if value in (None, ""):
            return None
        if isinstance(value, bool):
            return value
        if isinstance(value, int):
            return bool(value)
        text = str(value).strip().lower()
        if text in {"true", "yes", "1", "published", "active"}:
            return True
        if text in {"false", "no", "0", "draft", "inactive"}:
            return False
        return None

    def normalize_status(self, value: Any) -> DocumentStatus:
        """
        Normalize any incoming status-like value into the allowed enum.
        Unknown/unmapped values always become DocumentStatus.unknown.
        """
        if isinstance(value, bool):
            return DocumentStatus.published if value else DocumentStatus.draft

        text = (self.clean_text(value) or "").strip().lower()
        if not text:
            return DocumentStatus.unknown

        if text in {"true", "1", "yes", "y", "published", "publish", "live", "public"}:
            return DocumentStatus.published
        if text in {"false", "0", "no", "n", "draft", "wip", "in_review", "in review"}:
            return DocumentStatus.draft

        if text in {"archived", "archive", "inactive", "deprecated"}:
            return DocumentStatus.archived
        if text == "unknown":
            return DocumentStatus.unknown

        return DocumentStatus.unknown

    def parse_tags(self, value: Any) -> list[str]:
        if value is None:
            return []
        if isinstance(value, list):
            raw = value
        elif isinstance(value, str):
            raw = value.split(",")
        else:
            raw = [value]
        tags: list[str] = []
        for item in raw:
            tag = self.clean_text(item)
            if tag:
                tags.append(tag.lower())
        return sorted(set(tags))

    def parse_organization_name(self, value: Any) -> str | None:
        # Do not split on commas: they are often part of organization names.
        return self.clean_text(value)

    def validate_record(self, record: Any) -> dict[str, Any]:
        if not isinstance(record, dict):
            raise ValueError("record is not a JSON object")
        external_id = self.clean_text(record.get("external_id"))
        title = self.clean_text(record.get("title"))
        if not external_id:
            raise ValueError("external_id is required")
        if not title:
            raise ValueError("title is required")
        return record

    def document_payload(self, record: dict[str, Any], *, source_file: str) -> dict[str, Any]:
        title = self.clean_text(record.get("title")) or ""
        abstract = self.clean_text(record.get("abstract"))
        body = self.clean_text(record.get("body"))
        citation_count = self.parse_int(record.get("citation_count"))
        relevance_score = self.parse_float(record.get("relevance_score"))
        word_count = self.parse_int(record.get("word_count"))
        open_access = self.parse_bool(record.get("open_access"))
        peer_reviewed = self.parse_bool(record.get("peer_reviewed"))
        digest = content_hash(title, abstract, body)
        keywords = extract_keywords(title, abstract, body)
        return {
            "external_id": self.clean_text(record.get("external_id")) or "",
            "source_file": source_file,
            "source_name": self.clean_text(record.get("source_name")),
            "title": title,
            "abstract": abstract,
            "body": body,
            "status": self.normalize_status(record.get("status")),
            "language": self.clean_text(record.get("language")),
            "document_type": self.clean_text(record.get("document_type")),
            "region": self.clean_text(record.get("region")),
            "url": self.clean_text(record.get("url")),
            "doi": self.clean_text(record.get("doi")),
            "citation_count": citation_count,
            "relevance_score": relevance_score,
            "word_count": word_count,
            "page_count": self.parse_int(record.get("page_count")),
            "version": self.clean_text(record.get("version")),
            "open_access": open_access,
            "peer_reviewed": peer_reviewed,
            "published_at": self.parse_date(record.get("published_at")),
            "updated_at": self.parse_date(record.get("updated_at")),
            "content_hash": digest,
            "keywords": ",".join(keywords),
            "quality_score": calculate_quality_score(
                citation_count=citation_count,
                relevance_score=relevance_score,
                word_count=word_count,
                peer_reviewed=peer_reviewed,
                open_access=open_access,
            ),
        }

