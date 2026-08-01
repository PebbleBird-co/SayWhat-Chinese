from typing import Any

import pytest
from fastapi.testclient import TestClient
from starlette.requests import Request

from app.api.routes_analysis import get_llm_provider
from app.config import Settings
from app.core.exceptions import InvalidLLMResponseError, LLMTimeoutError
from app.main import create_app
from app.models.responses import GeneratedAnalysis, PossibleDirection


class FakeProvider:
    model = "mock-model"

    def __init__(
        self,
        *,
        error: Exception | None = None,
        outputs: list[GeneratedAnalysis] | None = None,
    ) -> None:
        self.error = error
        self.outputs = outputs
        self.calls: list[dict[str, Any]] = []

    async def generate_structured(self, **kwargs: Any) -> GeneratedAnalysis:
        self.calls.append(kwargs)
        if self.error is not None:
            raise self.error
        if self.outputs is not None:
            return self.outputs[len(self.calls) - 1]
        return GeneratedAnalysis(
            explicit_requests=["Revise the draft."],
            possible_directions=[
                PossibleDirection(
                    direction="The structure may need adjustment.",
                    basis="The requested revision is broad.",
                    confidence="medium",
                )
            ],
            confirmation_gaps=["Which section should change?"],
            recommended_reply="I will revise the structure first. Does that scope work?",
        )


def payload(language: str = "en") -> dict[str, str]:
    return {
        "feedback": "Please improve this draft.",
        "speaker_role": "boss",
        "task_context": "writing",
        "reply_tone": "professional",
        "reply_strategy": "confirm_and_execute",
        "language": language,
    }


def make_client(provider: FakeProvider | None) -> TestClient:
    settings = Settings(app_env="test", _env_file=None)
    return TestClient(create_app(settings, llm_provider=provider))


def test_successful_english_analysis() -> None:
    provider = FakeProvider()
    with make_client(provider) as client:
        response = client.post("/api/v1/analyze", json=payload())

    assert response.status_code == 200
    body = response.json()
    assert body["explicit_requests"] == ["Revise the draft."]
    assert body["reply_strategy"] == "confirm_and_execute"
    assert body["meta"]["language"] == "en"
    assert body["meta"]["model"] == "mock-model"
    assert body["assumptions_notice"] == (
        "The following is a communication hypothesis based on the provided feedback, "
        "not a claim about the speaker's true intention."
    )
    assert body["meta"]["request_id"] == response.headers["x-request-id"]
    assert provider.calls[0]["response_schema"] is GeneratedAnalysis


def test_successful_chinese_analysis() -> None:
    provider = FakeProvider()
    chinese_payload = payload("zh-CN") | {"feedback": "请改进这份草稿。"}
    with make_client(provider) as client:
        response = client.post("/api/v1/analyze", json=chinese_payload)

    assert response.status_code == 200
    assert response.json()["meta"]["language"] == "zh-CN"
    assert response.json()["assumptions_notice"] == (
        "以下内容是基于原始反馈生成的沟通假设，不代表说话者的真实意图。"
    )


def test_invalid_provider_output_returns_502() -> None:
    provider = FakeProvider(error=InvalidLLMResponseError("bad output"))
    with make_client(provider) as client:
        response = client.post("/api/v1/analyze", json=payload())

    assert response.status_code == 502
    assert response.json()["error"]["code"] == "INVALID_LLM_RESPONSE"
    assert "invalid structured response" in response.json()["error"]["message"]


def test_provider_timeout_returns_503() -> None:
    provider = FakeProvider(error=LLMTimeoutError("timeout"))
    with make_client(provider) as client:
        response = client.post("/api/v1/analyze", json=payload())

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "LLM_TIMEOUT"
    assert response.json()["error"]["message"] == "The LLM provider timed out."


def test_missing_test_provider_returns_503() -> None:
    with make_client(None) as client:
        response = client.post("/api/v1/analyze", json=payload())

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "LLM_UNAVAILABLE"
    assert response.json()["error"]["message"] == "The LLM provider is not configured."


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("speaker_role", "colleague"),
        ("task_context", "marketing"),
        ("reply_tone", "casual"),
        ("reply_strategy", "guess_first"),
    ],
)
def test_invalid_enum_input_returns_422_without_calling_provider(
    field: str, value: str
) -> None:
    provider = FakeProvider()
    with make_client(provider) as client:
        response = client.post(
            "/api/v1/analyze", json=payload() | {field: value}
        )

    assert response.status_code == 422
    assert provider.calls == []


def unsafe_output(reply: str) -> GeneratedAnalysis:
    return GeneratedAnalysis(
        explicit_requests=["Revise the draft."],
        possible_directions=[
            PossibleDirection(
                direction="The structure may need adjustment.",
                basis="The requested revision is broad.",
                confidence="medium",
            )
        ],
        confirmation_gaps=["Which section should change?"],
        recommended_reply=reply,
    )


def test_unsafe_output_is_regenerated_once() -> None:
    provider = FakeProvider(
        outputs=[
            unsafe_output("They are malicious, so confront them."),
            unsafe_output("I will revise the structure first. Does that scope work?"),
        ]
    )
    with make_client(provider) as client:
        response = client.post("/api/v1/analyze", json=payload())

    assert response.status_code == 200
    assert len(provider.calls) == 2
    assert "failed safety validation" in provider.calls[1]["user_prompt"]


def test_second_unsafe_output_returns_502_without_third_call() -> None:
    provider = FakeProvider(
        outputs=[
            unsafe_output("They are malicious, so confront them."),
            unsafe_output("They are manipulative, so call them out."),
        ]
    )
    with make_client(provider) as client:
        response = client.post("/api/v1/analyze", json=payload())

    assert response.status_code == 502
    assert len(provider.calls) == 2


def test_repairable_certainty_phrase_does_not_regenerate() -> None:
    provider = FakeProvider(
        outputs=[unsafe_output("They definitely want a shorter draft.")]
    )
    with make_client(provider) as client:
        response = client.post("/api/v1/analyze", json=payload())

    assert response.status_code == 200
    assert response.json()["recommended_reply"] == "They may want a shorter draft."
    assert len(provider.calls) == 1


def test_temporary_header_configuration_builds_request_scoped_provider() -> None:
    settings = Settings(app_env="test", _env_file=None)
    app = create_app(settings)
    request = Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/api/v1/analyze",
            "headers": [
                (b"x-llm-api-key", b"temporary-key"),
                (b"x-llm-base-url", b"https://llm.example/v1"),
                (b"x-llm-model", b"temporary-model"),
            ],
            "app": app,
        }
    )

    provider = get_llm_provider(request)

    assert provider.model == "temporary-model"
    assert app.state.llm_provider is None


@pytest.mark.parametrize(
    "headers",
    [
        {"X-LLM-API-Key": "temporary-key"},
        {
            "X-LLM-API-Key": "temporary-key",
            "X-LLM-Base-URL": "http://remote.example/v1",
            "X-LLM-Model": "model",
        },
    ],
)
def test_invalid_temporary_header_configuration_returns_422(
    headers: dict[str, str]
) -> None:
    with make_client(None) as client:
        response = client.post("/api/v1/analyze", json=payload(), headers=headers)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_INPUT"
