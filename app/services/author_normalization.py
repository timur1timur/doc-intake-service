import re
from typing import Any


UNKNOWN_AUTHOR_VALUES = {"", "n/a", "na", "none", "unknown"}


def _clean_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def normalize_author_names(value: Any) -> list[str]:
    text = _clean_text(value)
    if not text or text.lower() in UNKNOWN_AUTHOR_VALUES:
        return []

    # Prefer semicolon as multi-author separator.
    if ";" in text:
        parts = [part.strip() for part in text.split(";") if part.strip()]
    else:
        # Split on " and " only if it looks like multiple authors and no comma-format name is present.
        if " and " in text.lower() and text.count(",") == 0:
            parts = [part.strip() for part in re.split(r"(?i)\\s+and\\s+", text) if part.strip()]
        else:
            parts = [text.strip()]

    normalized: list[str] = []
    for part in parts:
        # Handle "Last, First" -> "First Last" (keep commas inside organization names elsewhere).
        if part.count(",") == 1:
            last, first = [p.strip() for p in part.split(",", 1)]
            if first and last:
                part = f"{first} {last}"
        part = re.sub(r"\\s+", " ", part).strip()
        if part and part.lower() not in UNKNOWN_AUTHOR_VALUES:
            normalized.append(part)
    # De-dupe preserving order.
    seen: set[str] = set()
    result: list[str] = []
    for name in normalized:
        key = name.lower()
        if key not in seen:
            seen.add(key)
            result.append(name)
    return result
