import pytest
from pydantic import ValidationError

from app.models.enums import ReplyStrategy, ReplyTone
from app.models.requests import AnalyzeFeedbackRequest, RegenerateReplyRequest
from app.models.responses import AnalyzeFeedbackResponse


def valid_payload() -> dict[str, str]:
    return {
        "feedback": "  Please revise this.  ",
        "speaker_role": "boss",
        "task_context": "writing",
    }


def test_request_trims_feedback_and_applies_defaults() -> None:
    request = AnalyzeFeedbackRequest.model_validate(valid_payload())

    assert request.feedback == "Please revise this."
    assert request.reply_tone is ReplyTone.professional
    assert request.reply_strategy is ReplyStrategy.confirm_and_execute
    assert request.language == "zh-CN"


@pytest.mark.parametrize("feedback", ["", " ", "a", "...!?", "😀🎉"])
def test_request_rejects_invalid_feedback(feedback: str) -> None:
    payload = valid_payload() | {"feedback": feedback}

    with pytest.raises(ValidationError):
        AnalyzeFeedbackRequest.model_validate(payload)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("speaker_role", "colleague"),
        ("task_context", "marketing"),
        ("reply_tone", "casual"),
        ("reply_strategy", "guess_first"),
        ("language", "fr"),
    ],
)
def test_request_rejects_unknown_enum_values(field: str, value: str) -> None:
    payload = valid_payload() | {field: value}

    with pytest.raises(ValidationError):
        AnalyzeFeedbackRequest.model_validate(payload)


def test_request_rejects_feedback_over_configured_maximum(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.config import get_settings

    monkeypatch.setenv("MAX_INPUT_CHARS", "5")
    get_settings.cache_clear()

    with pytest.raises(ValidationError, match="must not exceed 5"):
        AnalyzeFeedbackRequest.model_validate(valid_payload() | {"feedback": "abcdef"})


def valid_response_payload() -> dict[str, object]:
    return {
        "explicit_requests": ["Revise the draft."],
        "possible_directions": [
            {
                "direction": "The structure may need adjustment.",
                "basis": "The requested revision is not specific.",
                "confidence": "medium",
            }
        ],
        "confirmation_gaps": ["Which section should change?"],
        "recommended_reply": "I will revise the structure first. Does that scope work?",
        "reply_strategy": "confirm_and_execute",
        "assumptions_notice": "This is a communication hypothesis.",
        "meta": {
            "request_id": "request-id",
            "model": "test-model",
            "language": "en",
            "processing_ms": 10,
        },
    }


def test_analysis_response_validates_nested_schema() -> None:
    response = AnalyzeFeedbackResponse.model_validate(valid_response_payload())

    assert response.possible_directions[0].confidence == "medium"


def test_analysis_response_rejects_unsupported_keys() -> None:
    payload = valid_response_payload() | {"unsupported": "value"}

    with pytest.raises(ValidationError):
        AnalyzeFeedbackResponse.model_validate(payload)


def test_reply_request_trims_analysis_context_items() -> None:
    request = RegenerateReplyRequest(
        feedback="Please improve this.",
        explicit_requests=["  Revise it.  "],
        possible_directions=["  The structure may need work.  "],
        confirmation_gaps=["  Which section?  "],
        speaker_role="boss",
        task_context="writing",
    )

    assert request.explicit_requests == ["Revise it."]
    assert request.possible_directions == ["The structure may need work."]
    assert request.confirmation_gaps == ["Which section?"]
