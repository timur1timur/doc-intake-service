from collections import Counter
from app.repositories.stats_repository import StatsRepository
from app.schemas.stats import CountItem, IngestionQualityStats, StatsResponse


def _count_items(rows: list[tuple[object | None, int]], limit: int = 20) -> list[CountItem]:
    items: list[CountItem] = []
    for name, count in rows[:limit]:
        if name is None:
            items.append(CountItem(name="unknown", count=count))
        else:
            value = getattr(name, "value", name)
            items.append(CountItem(name=str(value), count=count))
    return items


class StatsService:
    def __init__(self, repository: StatsRepository) -> None:
        self.repository = repository

    def get_stats(self) -> StatsResponse:
        keyword_counts: Counter[str] = Counter()
        for value in self.repository.keyword_values():
            keyword_counts.update(item for item in (value or "").split(",") if item)

        ingestion_quality = IngestionQualityStats(
            raw_records=self.repository.raw_record_count(),
            stg_valid=self.repository.stg_valid_count(),
            stg_invalid=self.repository.stg_invalid_count(),
            clean_inserted=self.repository.clean_inserted_total(),
            clean_updated=self.repository.clean_updated_total(),
            ingestion_errors=self.repository.ingestion_error_count(),
            top_ingestion_errors=_count_items(self.repository.top_ingestion_errors()),
        )

        return StatsResponse(
            documents=self.repository.document_count(),
            authors=self.repository.author_count(),
            organizations=self.repository.organization_count(),
            tags=self.repository.tag_count(),
            duplicate_documents=self.repository.duplicate_document_count(),
            ingestion_runs=self.repository.ingestion_run_count(),
            by_status=_count_items(self.repository.by_status()),
            by_tag=_count_items(self.repository.by_tag()),
            by_organization=_count_items(self.repository.by_organization()),
            top_keywords=[CountItem(name=name, count=count) for name, count in keyword_counts.most_common(20)],
            ingestion_quality=ingestion_quality,
        )
