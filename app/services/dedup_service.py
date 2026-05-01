import hashlib
import re


def content_hash(title: str, abstract: str | None, body: str | None) -> str:
    normalized = " ".join([title or "", abstract or "", body or ""]).lower()
    normalized = re.sub(r"\s+", " ", normalized).strip()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()
