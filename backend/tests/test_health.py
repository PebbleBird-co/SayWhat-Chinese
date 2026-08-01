from uuid import UUID

from fastapi.testclient import TestClient


def test_health_endpoint(client: TestClient) -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "clarify-feedback-backend",
    }
    UUID(response.headers["x-request-id"])


def test_openapi_document_loads(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    assert "/api/v1/health" in response.json()["paths"]
    assert "/api/v1/analyze" in response.json()["paths"]
    assert "/api/v1/reply" in response.json()["paths"]


def test_openapi_docs_page_loads(client: TestClient) -> None:
    response = client.get("/docs")

    assert response.status_code == 200
    assert "swagger-ui" in response.text
