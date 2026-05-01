
def calculate_quality_score(
    *,
    citation_count: int | None,
    relevance_score: float | None,
    word_count: int | None,
    peer_reviewed: bool | None,
    open_access: bool | None,
) -> float:
    citation_component = min((citation_count or 0) / 500, 1.0) * 35
    relevance_component = min(max(relevance_score or 0, 0), 1.0) * 35
    length_component = min((word_count or 0) / 10000, 1.0) * 15
    peer_component = 10 if peer_reviewed else 0
    access_component = 5 if open_access else 0
    return round(citation_component + relevance_component + length_component + peer_component + access_component, 2)
