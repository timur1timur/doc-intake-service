import os
from pathlib import Path

os.environ["DATABASE_URL"] = "sqlite:///./test_document_intake.db"
os.environ["LOG_DIR"] = "test_logs"
os.environ["INGESTIONS_INLINE"] = "1"

import pytest
from fastapi.testclient import TestClient
from app.database import Base, engine
from app.main import app


@pytest.fixture(autouse=True)
def reset_database() -> None:
    engine.dispose()
    Path("test_document_intake.db").unlink(missing_ok=True)
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
    Path("test_document_intake.db").unlink(missing_ok=True)


@pytest.fixture
def client() -> TestClient:
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def fixture_path() -> str:
    return "tests/fixtures/test_data.jsonl"
