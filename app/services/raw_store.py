from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True)
class RawRecord:
    run_id: int
    source_file: str
    line_number: int
    raw_json: str
    inserted_at: datetime


class RawStore(Protocol):
    def ensure_schema(self) -> None: ...

    def write(self, record: RawRecord) -> int | None: ...


class NullRawStore:
    def ensure_schema(self) -> None:
        return

    def write(self, record: RawRecord) -> int | None:
        return None
