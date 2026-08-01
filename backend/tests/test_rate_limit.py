import asyncio
from typing import Any

from fastapi.testclient import TestClient

from app.config import Settings
from app.core.rate_limit import InMemoryRateLimiter
from app.main import create_app
from app.models.responses import GeneratedAnalysis, GeneratedReply, PossibleDirection


class MultiEndpointProvider:
    model = "rate-limit-model"

    async def generate_structured(self, **kwargs: Any) -> GeneratedAnalysis | GeneratedReply:
        if kwargs["response_schema"] is GeneratedReply:
            return GeneratedReply(recommended_reply="I will revise one section first.")
        return GeneratedAnalysis(
            explicit_requests=["Revise the draft."],
            possible_directions=[
                PossibleDirection(
                    direction="The structure may need work.",
                    basis="The feedback is broad.",
                    confidence="medium",
                )
            ],
            confirmation_gaps=["Which section should change?"],
            recommended_reply="I will revise one section first.",
        )


def analyze_payload() -> dict[str, str]:
    return {
        "feedback": "Please revise this draft.",
        "speaker_role": "boss",
        "task_context": "writing",
        "language": "en",
    }


def reply_payload() -> dict[str, object]:
    return {
        **analyze_payload(),
        "explicit_requests": ["Revise the draft."],
        "possible_directions": ["The structure may need work."],
        "confirmation_gaps": ["Which section should change?"],
    }


def test_rate_limiter_expires_requests_after_window() -> None:
    now = [100.0]
    limiter = InMemoryRateLimiter(
        requests=2, window_seconds=10, clock=lambda: now[0]
    )

    assert asyncio.run(limiter.check("client")) is None
    assert asyncio.run(limiter.check("client")) is None
    assert asyncio.run(limiter.check("client")) == 10
    now[0] = 110.0
    assert asyncio.run(limiter.check("client")) is None


def test_analysis_and_reply_share_limit_while_health_is_exempt() -> None:
    settings = Settings(
        app_env="test",
        rate_limit_requests=2,
        rate_limit_window_seconds=60,
        _env_file=None,
    )
    app = create_app(settings, llm_provider=MultiEndpointProvider())

    with TestClient(app) as client:
        for _ in range(5):
            assert client.get("/api/v1/health").status_code == 200
        assert client.post("/api/v1/analyze", json=analyze_payload()).status_code == 200
        assert client.post("/api/v1/reply", json=reply_payload()).status_code == 200
        response = client.post("/api/v1/analyze", json=analyze_payload())

    assert response.status_code == 429
    assert response.json()["error"]["code"] == "RATE_LIMITED"
    assert "Retry in" in response.json()["error"]["message"]
    assert response.headers["retry-after"] == "60"
    assert response.json()["error"]["request_id"] == response.headers["x-request-id"]
