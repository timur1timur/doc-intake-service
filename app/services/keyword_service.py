import re
from collections import Counter

STOPWORDS = {
    "about",
    "after",
    "also",
    "and",
    "are",
    "body",
    "for",
    "from",
    "into",
    "longer",
    "short",
    "text",
    "the",
    "this",
    "with",
}


def extract_keywords(*parts: str | None, limit: int = 8) -> list[str]:
    text = " ".join(part or "" for part in parts).lower()
    words = re.findall(r"[a-z][a-z\-]{2,}", text)
    counts = Counter(word for word in words if word not in STOPWORDS)
    return [word for word, _ in counts.most_common(limit)]
