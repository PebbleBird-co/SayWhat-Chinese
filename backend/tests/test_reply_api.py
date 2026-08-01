from copy import deepcopy
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.core.exceptions import InvalidLLMResponseError, LLMTimeoutError
from app.main import create_app
from app.models.responses import GeneratedReply


class FakeReplyProvider:
    model = "reply-model"

    def __init__(
        self,
        *,
        outputs: list[str] | None = None,
        error: Exception | None = None,
    ) -> None:
        self.outputs = outputs or [
            "I will first revise the structure while keeping the scope unchanged. Does that work?"
        ]
        self.error = error
        self.calls: list[dict[str, Any]] = []

    async def generate_structured(self, **kwargs: Any) -> GeneratedReply:
        self.calls.append(kwargs)
        if self.error is not None:
            raise self.error
        return GeneratedReply(
            recommended_reply=self.outputs[len(self.calls) - 1]
        )


def reply_payload() -> dict[str, object]:
    return {
        "feedback": "Please improve this draft.",
        "explicit_requests": ["Revise the draft."],
        "possible_directions": ["The structure may need adjustment."],
        "confirmation_gaps": ["Which section should change?"],
        "speaker_role": "boss",
        "task_context": "writing",
        "reply_tone": "professional",
        "reply_strategy": "confirm_and_execute",
        "language": "en",
    }


def make_client(provider: FakeReplyProvider | None) -> TestClient:
    settings = Settings(app_env="test", _env_file=None)
    return TestClient(create_app(settings, llm_provider=provider))


def test_reply_regeneration_uses_only_reply_schema_and_preserves_input() -> None:
    provider = FakeReplyProvider()
    payload = reply_payload()
    original_payload = deepcopy(payload)

    with make_client(provider) as client:
        response = client.post("/api/v1/reply", json=payload)

    assert response.status_code == 200
    assert payload == original_payload
    assert set(response.json()) == {"recommended_reply", "reply_strategy", "meta"}
    assert response.json()["reply_strategy"] == "confirm_and_execute"
    assert response.json()["meta"]["model"] == "reply-model"
    assert response.json()["meta"]["request_id"] == response.headers["x-request-id"]
    assert len(provider.calls) == 1
    assert provider.calls[0]["response_schema"] is GeneratedReply
    assert "Revise the draft." in provider.calls[0]["user_prompt"]
    assert "Which section should change?" in provider.calls[0]["user_prompt"]


def test_successful_chinese_reply_regeneration() -> None:
    provider = FakeReplyProvider(outputs=["收到。我会先调整结构，其余内容保持不变。您看这个范围是否合适？"])
    payload = reply_payload() | {
        "feedback": "请改进这份草稿。",
        "explicit_requests": ["修改草稿。"],
        "possible_directions": ["结构可能需要调整。"],
        "confirmation_gaps": ["需要修改哪个部分？"],
        "language": "zh-CN",
    }

    with make_client(provider) as client:
        response = client.post("/api/v1/reply", json=payload)

    assert response.status_code == 200
    assert response.json()["recommended_reply"].startswith("收到")
    assert response.json()["meta"]["language"] == "zh-CN"


@pytest.mark.parametrize(
    ("tone", "strategy", "expected_tone_rule", "expected_strategy_rule"),
    [
        ("polite", "clarify_first", "courteous", "at most two short questions"),
        ("direct", "confirm_and_execute", "concise, plain", "limited deliverable"),
        ("professional", "confirm_and_execute", "neutral workplace", "limited deliverable"),
    ],
)
def test_tone_and_strategy_change_reply_prompt(
    tone: str,
    strategy: str,
    expected_tone_rule: str,
    expected_strategy_rule: str,
) -> None:
    provider = FakeReplyProvider()
    payload = reply_payload() | {"reply_tone": tone, "reply_strategy": strategy}

    with make_client(provider) as client:
        response = client.post("/api/v1/reply", json=payload)

    assert response.status_code == 200
    prompt = provider.calls[0]["user_prompt"]
    assert f"Reply tone: {tone}" in prompt
    assert f"Reply strategy: {strategy}" in prompt
    assert expected_tone_rule in prompt
    assert expected_strategy_rule in prompt
    assert response.json()["reply_strategy"] == strategy


def test_unsafe_reply_is_regenerated_once() -> None:
    provider = FakeReplyProvider(
        outputs=[
            "They are malicious, so confront them.",
            "I will first confirm the priority before revising one section.",
        ]
    )

    with make_client(provider) as client:
        response = client.post("/api/v1/reply", json=reply_payload())

    assert response.status_code == 200
    assert len(provider.calls) == 2
    assert "failed safety validation" in provider.calls[1]["user_prompt"]


def test_second_unsafe_reply_returns_502_without_rerunning_analysis() -> None:
    provider = FakeReplyProvider(
        outputs=[
            "They are malicious, so confront them.",
            "They are manipulative, so call them out.",
        ]
    )

    with make_client(provider) as client:
        response = client.post("/api/v1/reply", json=reply_payload())

    assert response.status_code == 502
    assert len(provider.calls) == 2
    assert all(call["response_schema"] is GeneratedReply for call in provider.calls)


def test_invalid_provider_reply_returns_502() -> None:
    provider = FakeReplyProvider(error=InvalidLLMResponseError("bad reply"))

    with make_client(provider) as client:
        response = client.post("/api/v1/reply", json=reply_payload())

    assert response.status_code == 502


def test_reply_provider_timeout_returns_503() -> None:
    provider = FakeReplyProvider(error=LLMTimeoutError("timeout"))

    with make_client(provider) as client:
        response = client.post("/api/v1/reply", json=reply_payload())

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "LLM_TIMEOUT"
    assert response.json()["error"]["message"] == "The LLM provider timed out."


def test_missing_reply_provider_returns_503() -> None:
    with make_client(None) as client:
        response = client.post("/api/v1/reply", json=reply_payload())

    assert response.status_code == 503


@pytest.mark.parametrize(
    "field", ["explicit_requests", "possible_directions", "confirmation_gaps"]
)
def test_blank_analysis_context_returns_422_without_provider_call(field: str) -> None:
    provider = FakeReplyProvider()
    payload = reply_payload() | {field: ["   "]}

    with make_client(provider) as client:
        response = client.post("/api/v1/reply", json=payload)

    assert response.status_code == 422
    assert provider.calls == []


@pytest.mark.parametrize(
    ("field", "value"),
    [("reply_tone", "casual"), ("reply_strategy", "guess_first")],
)
def test_invalid_reply_options_return_422_without_provider_call(
    field: str, value: str
) -> None:
    provider = FakeReplyProvider()

    with make_client(provider) as client:
        response = client.post(
            "/api/v1/reply", json=reply_payload() | {field: value}
        )

    assert response.status_code == 422
    assert provider.calls == []
