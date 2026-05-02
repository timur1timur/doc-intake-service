from datetime import datetime
from types import SimpleNamespace
from app.main import app
from app.schemas.document import DocumentDetail, DocumentListItem, DocumentPage
from app.schemas.stats import CountItem, StatsResponse
from app.dependencies import get_document_service
from app.dependencies import get_ingestion_service
from app.dependencies import get_stats_service


class FakeDocumentService:
    def get_page(self, **kwargs) -> DocumentPage:
        return DocumentPage(
            total=1,
            limit=kwargs["limit"],
            offset=kwargs["offset"],
            items=[
                DocumentListItem(
                    id=10,
                    external_id="mock-doc",
                    source_file="mock.jsonl",
                    title="Mocked Document",
                    status="published",
                    published_at=None,
                    document_type=None,
                    region=None,
                    keywords=["mocked"],
                    quality_score=9.5,
                    duplicate_of_id=None,
                )
            ],
        )

    def get_detail(self, document_id: int) -> DocumentDetail | None:
        if document_id != 10:
            return None
        return DocumentDetail(
            id=10,
            external_id="mock-doc",
            source_file="mock.jsonl",
            title="Mocked Document",
            status="published",
            published_at=None,
            document_type=None,
            region=None,
            keywords=["mocked"],
            quality_score=9.5,
            duplicate_of_id=None,
            abstract=None,
            body=None,
            source_name=None,
            language=None,
            url=None,
            doi=None,
            citation_count=None,
            relevance_score=None,
            word_count=None,
            page_count=None,
            version=None,
            open_access=None,
            peer_reviewed=None,
            updated_at=None,
            authors=[],
            organizations=[],
            tags=[],
        )


class FakeIngestionService:
    def get_or_create_run(self, source: str):
        # Match the real service interface used by the router.
        return self.ingest_source(source, run_id=99), True

    def ingest_source(self, source: str, *, run_id: int | None = None) -> SimpleNamespace:
        return SimpleNamespace(
            id=run_id or 99,
            source=source,
            status="queued",
            started_at=datetime(2024, 1, 1, 0, 0, 0),
            ended_at=datetime(2024, 1, 1, 0, 0, 1),
            records_processed=1,
            records_inserted=1,
            records_updated=0,
            records_skipped=0,
            errors_count=0,
            duplicates_found=0,
            keywords_extracted=1,
            log_path=None,
        )


class FakeStatsService:
    def get_stats(self) -> StatsResponse:
        return StatsResponse(
            documents=3,
            authors=2,
            organizations=1,
            tags=1,
            duplicate_documents=0,
            ingestion_runs=1,
            by_status=[CountItem(name="published", count=3)],
            by_tag=[],
            by_organization=[],
            top_keywords=[],
            ingestion_quality={
                "raw_records": 3,
                "stg_valid": 3,
                "stg_invalid": 0,
                "clean_inserted": 3,
                "clean_updated": 0,
                "ingestion_errors": 0,
                "top_ingestion_errors": [],
            },
        )


def test_document_service_can_be_overridden(client) -> None:
    app.dependency_overrides[get_document_service] = lambda: FakeDocumentService()

    response = client.get("/api/v1/documents")
    assert response.status_code == 200
    assert response.json()["items"][0]["title"] == "Mocked Document"

    response = client.get("/api/v1/documents/10")
    assert response.status_code == 200
    assert response.json()["external_id"] == "mock-doc"


def test_ingestion_service_can_be_overridden(client) -> None:
    app.dependency_overrides[get_ingestion_service] = lambda: FakeIngestionService()

    response = client.post("/api/v1/ingestions", json={"file_path": "mock-source"})
    assert response.status_code == 200
    assert response.json()["source"] == "mock-source"
    assert response.json()["records_inserted"] == 1


def test_stats_service_can_be_overridden(client) -> None:
    app.dependency_overrides[get_stats_service] = lambda: FakeStatsService()

    response = client.get("/api/v1/stats")
    assert response.status_code == 200
    assert response.json()["documents"] == 3
