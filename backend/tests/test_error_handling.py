from typing import Any

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.models.responses import ErrorResponse


class CrashingProvider:
    model = "crashing-model"

    async def generate_structured(self, **_: Any) -> None:
        raise RuntimeError("secret internal provider details")


def payload() -> dict[str, str]:
    return {
        "feedback": "Please revise this.",
        "speaker_role": "boss",
        "task_context": "writing",
        "language": "en",
    }


def test_validation_error_uses_consistent_schema() -> None:
    settings = Settings(app_env="test", _env_file=None)
    with TestClient(create_app(settings, llm_provider=CrashingProvider())) as client:
        response = client.post("/api/v1/analyze", json=payload() | {"speaker_role": "invalid"})

    assert response.status_code == 422
    error = ErrorResponse.model_validate(response.json()).error
    assert error.code == "INVALID_INPUT"
    assert error.request_id == response.headers["x-request-id"]


def test_unexpected_error_hides_internal_details() -> None:
    settings = Settings(app_env="test", _env_file=None)
    app = create_app(settings, llm_provider=CrashingProvider())

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.post("/api/v1/analyze", json=payload())

    assert response.status_code == 500
    error = ErrorResponse.model_validate(response.json()).error
    assert error.code == "INTERNAL_ERROR"
    assert error.message == "An unexpected internal error occurred."
    assert "secret internal provider details" not in response.text
    assert error.request_id == response.headers["x-request-id"]


def test_not_found_response_uses_consistent_schema() -> None:
    settings = Settings(app_env="test", _env_file=None)
    with TestClient(create_app(settings)) as client:
        response = client.get("/does-not-exist")

    assert response.status_code == 404
    assert ErrorResponse.model_validate(response.json()).error.code == "INVALID_INPUT"
