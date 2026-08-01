import logging

import pytest
from fastapi.testclient import TestClient


def test_cors_allows_configured_origin(client: TestClient) -> None:
    response = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "x-request-id" in response.headers


@pytest.mark.parametrize("path", ["/api/v1/analyze", "/api/v1/reply"])
def test_cors_preflight_allows_local_frontend_for_post_routes(
    client: TestClient, path: str
) -> None:
    response = client.options(
        path,
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert response.headers["access-control-allow-credentials"] == "true"


def test_cors_does_not_allow_unconfigured_origin(client: TestClient) -> None:
    response = client.options(
        "/api/v1/analyze",
        headers={
            "Origin": "https://unconfigured.example",
            "Access-Control-Request-Method": "POST",
        },
    )

    assert "access-control-allow-origin" not in response.headers


def test_cors_allows_temporary_llm_configuration_headers(client: TestClient) -> None:
    response = client.options(
        "/api/v1/analyze",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": (
                "content-type,x-llm-api-key,x-llm-base-url,x-llm-model"
            ),
        },
    )

    assert response.status_code == 200
    allowed_headers = response.headers["access-control-allow-headers"].lower()
    assert "x-llm-api-key" in allowed_headers
    assert "x-llm-base-url" in allowed_headers
    assert "x-llm-model" in allowed_headers


def test_access_log_contains_request_metadata(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO, logger="app.access"):
        response = client.get("/api/v1/health")

    record = next(record for record in caplog.records if record.message == "Request completed")
    assert record.route == "/api/v1/health"
    assert record.method == "GET"
    assert record.status_code == 200
    assert record.processing_ms >= 0
    assert record.request_id == response.headers["x-request-id"]
