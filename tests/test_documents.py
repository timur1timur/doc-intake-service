
def test_documents_can_be_filtered_and_retrieved(client, fixture_path: str) -> None:
    response = client.post("/api/v1/ingestions", json={"file_path": fixture_path})
    assert response.status_code == 200

    response = client.get("/api/v1/documents", params={"tag": "climate", "organization": "World Resources Institute"})
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert body["items"][0]["keywords"]

    document_id = body["items"][0]["id"]
    response = client.get(f"/api/v1/documents/{document_id}")
    assert response.status_code == 200
    detail = response.json()
    assert detail["authors"][0]["name"] == "Ada Lovelace"
    assert detail["organizations"][0]["name"] == "World Resources Institute"


def test_documents_support_status_and_text_search(client, fixture_path: str) -> None:
    response = client.post("/api/v1/ingestions", json={"file_path": fixture_path})
    assert response.status_code == 200

    response = client.get("/api/v1/documents", params={"status": "published", "search": "energy"})
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert body["items"][0]["title"] == "Climate Policy Report"


def test_missing_document_returns_404(client) -> None:
    response = client.get("/api/v1/documents/999999")
    assert response.status_code == 404
