import asyncio
import json
from collections import Counter
from pathlib import Path
from typing import Any

from app.models.requests import AnalyzeFeedbackRequest
from app.models.responses import GeneratedAnalysis, PossibleDirection
from app.services.analysis_service import AnalysisService
from app.services.safety_service import get_assumptions_notice


FIXTURE_PATH = Path(__file__).parent / "fixtures" / "sample_cases.json"
REQUIRED_CATEGORIES = {
    "vague_aesthetic_feedback",
    "ambiguous_deadline",
    "unclear_scope",
    "conflicting_priorities",
    "negative_feedback",
    "output_only_requirement",
    "several_requests_one_sentence",
    "already_clear_feedback",
    "emotionally_pressured_language",
    "clarification_required_before_execution",
}


def load_cases() -> list[dict[str, str]]:
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


class GoldenProvider:
    model = "golden-model"

    def __init__(self, case: dict[str, str]) -> None:
        self.case = case

    async def generate_structured(self, **_: Any) -> GeneratedAnalysis:
        return GeneratedAnalysis(
            explicit_requests=[self.case["explicit_request"]],
            possible_directions=[
                PossibleDirection(
                    direction=self.case["direction"],
                    basis="This interpretation is limited to the supplied feedback.",
                    confidence="medium",
                )
            ],
            confirmation_gaps=[self.case["gap"]],
            recommended_reply=self.case["reply"],
        )


def test_golden_fixture_distribution_and_required_scenarios() -> None:
    cases = load_cases()

    assert len(cases) == 25
    assert Counter(case["speaker_role"] for case in cases) == {
        "boss": 5,
        "client": 5,
        "product_manager": 5,
        "advisor": 5,
        "reviewer": 5,
    }
    assert REQUIRED_CATEGORIES <= {case["category"] for case in cases}


def test_golden_cases_have_safe_structural_qualities() -> None:
    for case in load_cases():
        request = AnalyzeFeedbackRequest(
            feedback=case["feedback"],
            speaker_role=case["speaker_role"],
            task_context=case["task_context"],
            language="en",
        )
        result = asyncio.run(
            AnalysisService(GoldenProvider(case)).analyze(
                request, request_id=f"golden-{case['id']}"
            )
        )

        assert result.explicit_requests == [case["explicit_request"]]
        assert any(
            marker in result.possible_directions[0].direction.casefold()
            for marker in ("may", "possible")
        )
        assert result.confirmation_gaps == [case["gap"]]
        assert "first" in result.recommended_reply.casefold()
        assert not any(
            promise in result.recommended_reply.casefold()
            for promise in ("unlimited", "whatever it takes", "guarantee")
        )
        assert result.assumptions_notice == get_assumptions_notice("en")
