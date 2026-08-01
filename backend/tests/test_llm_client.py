import asyncio
import json

import httpx
import pytest

from app.llm.client import OpenAICompatibleProvider
from app.models.responses import GeneratedAnalysis


def generated_content() -> str:
    return json.dumps(
        {
            "explicit_requests": ["Revise the draft."],
            "possible_directions": [
                {
                    "direction": "The structure may need adjustment.",
                    "basis": "The requested revision is broad.",
                    "confidence": "medium",
                }
            ],
            "confirmation_gaps": ["Which section should change?"],
            "recommended_reply": "I will revise the structure first.",
        }
    )


def test_openai_compatible_request_uses_configured_endpoint_and_schema() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["authorization"] = request.headers["Authorization"]
        captured["payload"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": generated_content()}}]},
        )

    async def run() -> GeneratedAnalysis:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            provider = OpenAICompatibleProvider(
                api_key="secret-key",
                base_url="https://llm.example/v1/",
                model="example-model",
                max_retries=0,
                client=client,
            )
            return await provider.generate_structured(
                system_prompt="system", user_prompt="user", response_schema=GeneratedAnalysis
            )

    result = asyncio.run(run())

    assert result.explicit_requests == ["Revise the draft."]
    assert captured["url"] == "https://llm.example/v1/chat/completions"
    assert captured["authorization"] == "Bearer secret-key"
    request_payload = captured["payload"]
    assert isinstance(request_payload, dict)
    assert request_payload["model"] == "example-model"
    assert request_payload["response_format"]["type"] == "json_schema"


def test_invalid_json_gets_one_repair_request() -> None:
    calls = 0

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        content = "not-json" if calls == 1 else generated_content()
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    async def run() -> GeneratedAnalysis:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            provider = OpenAICompatibleProvider(
                api_key="key",
                base_url="https://llm.example/v1",
                model="model",
                max_retries=0,
                client=client,
            )
            return await provider.generate_structured(
                system_prompt="system", user_prompt="user", response_schema=GeneratedAnalysis
            )

    result = asyncio.run(run())

    assert result.recommended_reply
    assert calls == 2


def test_transient_provider_failure_is_retried(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = 0

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(503, json={"error": "temporarily unavailable"})
        return httpx.Response(
            200, json={"choices": [{"message": {"content": generated_content()}}]}
        )

    async def no_sleep(_: float) -> None:
        return None

    monkeypatch.setattr("app.llm.client.asyncio.sleep", no_sleep)

    async def run() -> GeneratedAnalysis:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            provider = OpenAICompatibleProvider(
                api_key="key",
                base_url="https://llm.example/v1",
                model="model",
                max_retries=1,
                client=client,
            )
            return await provider.generate_structured(
                system_prompt="system", user_prompt="user", response_schema=GeneratedAnalysis
            )

    result = asyncio.run(run())

    assert result.explicit_requests
    assert calls == 2


def test_json_schema_rejection_falls_back_to_json_object_once() -> None:
    formats: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        formats.append(payload["response_format"]["type"])
        if len(formats) == 1:
            return httpx.Response(
                400,
                json={"error": {"message": "response format unavailable"}},
            )
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": generated_content()}}]},
        )

    async def run() -> GeneratedAnalysis:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            provider = OpenAICompatibleProvider(
                api_key="key",
                base_url="https://llm.example/v1",
                model="model",
                max_retries=0,
                client=client,
            )
            return await provider.generate_structured(
                system_prompt="system",
                user_prompt="user",
                response_schema=GeneratedAnalysis,
            )

    result = asyncio.run(run())

    assert result.recommended_reply
    assert formats == ["json_schema", "json_object"]
