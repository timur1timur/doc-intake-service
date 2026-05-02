
def test_stats_returns_aggregates(client, fixture_path: str) -> None:
    response = client.post("/api/v1/ingestions", json={"file_path": fixture_path})
    assert response.status_code == 200

    response = client.get("/api/v1/stats")
    assert response.status_code == 200
    body = response.json()
    assert body["documents"] == 2
    assert body["authors"] == 1
    assert body["organizations"] == 1
    assert body["duplicate_documents"] == 1
    assert body["top_keywords"]
    assert body["ingestion_quality"]["raw_records"] > 0
    assert body["ingestion_quality"]["stg_valid"] > 0
    assert body["ingestion_quality"]["clean_inserted"] > 0
