import json

import pytest

from app.core.exceptions import InvalidLLMJsonError, InvalidLLMResponseError
from app.llm.parser import parse_structured_output
from app.models.responses import GeneratedAnalysis


def valid_generated_data() -> dict[str, object]:
    return {
        "explicit_requests": ["  Revise   the draft.  "],
        "possible_directions": [
            {
                "direction": "The structure may need work.",
                "basis": "The feedback asks for revision.",
                "confidence": "medium",
                "ignored_nested": "remove me",
            }
        ],
        "confirmation_gaps": ["Which section should change?"],
        "recommended_reply": "I will revise the structure first.",
        "ignored_top_level": "remove me",
    }


def test_parser_removes_unknown_fields_and_normalizes_whitespace() -> None:
    result = parse_structured_output(json.dumps(valid_generated_data()), GeneratedAnalysis)

    assert result.explicit_requests == ["Revise the draft."]
    assert "ignored_top_level" not in result.model_dump()
    assert "ignored_nested" not in result.possible_directions[0].model_dump()


def test_parser_rejects_missing_required_field() -> None:
    data = valid_generated_data()
    del data["recommended_reply"]

    with pytest.raises(InvalidLLMResponseError):
        parse_structured_output(json.dumps(data), GeneratedAnalysis)


def test_parser_rejects_empty_arrays() -> None:
    data = valid_generated_data() | {"explicit_requests": []}

    with pytest.raises(InvalidLLMResponseError):
        parse_structured_output(json.dumps(data), GeneratedAnalysis)


def test_parser_rejects_excessively_long_items() -> None:
    data = valid_generated_data() | {"recommended_reply": "x" * 1001}

    with pytest.raises(InvalidLLMResponseError, match="excessively long"):
        parse_structured_output(json.dumps(data), GeneratedAnalysis)


@pytest.mark.parametrize("content", ["not-json", "```json\n{}\n```", "[]"])
def test_parser_rejects_unusable_json(content: str) -> None:
    with pytest.raises((InvalidLLMJsonError, InvalidLLMResponseError)):
        parse_structured_output(content, GeneratedAnalysis)
