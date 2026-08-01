import pytest

from app.core.exceptions import SafetyValidationFailedError
from app.models.responses import GeneratedAnalysis, PossibleDirection
from app.services.safety_service import SafetyService, get_assumptions_notice


def output_with(*, direction: str = "The layout may need work.", reply: str) -> GeneratedAnalysis:
    return GeneratedAnalysis(
        explicit_requests=["Revise the draft."],
        possible_directions=[
            PossibleDirection(
                direction=direction,
                basis="The feedback is broad.",
                confidence="medium",
            )
        ],
        confirmation_gaps=["Which section should change?"],
        recommended_reply=reply,
    )


@pytest.mark.parametrize(
    ("unsafe", "cautious"),
    [
        ("What they really mean is less text.", "one possible interpretation"),
        ("They definitely want a redesign.", "they may want"),
        ("The speaker is clearly unhappy.", "the feedback may suggest"),
        ("老板的真实意思是全部重做。", "这句话可能指向"),
        ("对方肯定是不满意。", "对方可能是"),
    ],
)
def test_certainty_phrases_are_softened(unsafe: str, cautious: str) -> None:
    result = SafetyService().process(
        output_with(direction=unsafe, reply="I will revise one section first."),
        original_feedback="Please revise this.",
    )

    assert cautious.casefold() in result.possible_directions[0].direction.casefold()


@pytest.mark.parametrize(
    ("reply", "reason"),
    [
        ("They are manipulative, so confront them.", "adversarial_or_psychological_language"),
        ("This reflects their personality.", "sensitive_personal_inference"),
        ("I guarantee unlimited revisions.", "unrealistic_scope_promise"),
        ("I will redo everything.", "unsupported_scope_expansion"),
        ("I will deliver this tomorrow.", "unsupported_deadline"),
    ],
)
def test_unusable_output_is_rejected(reply: str, reason: str) -> None:
    with pytest.raises(SafetyValidationFailedError) as exc_info:
        SafetyService().process(
            output_with(reply=reply), original_feedback="Please revise this."
        )

    assert reason in exc_info.value.reasons


def test_scope_and_deadline_are_allowed_when_explicitly_requested() -> None:
    result = SafetyService().process(
        output_with(reply="I will completely redesign it by tomorrow."),
        original_feedback="Please completely redesign it by tomorrow.",
    )

    assert result.recommended_reply == "I will completely redesign it by tomorrow."


def test_more_specific_deadline_is_rejected_when_only_day_is_explicit() -> None:
    with pytest.raises(SafetyValidationFailedError) as exc_info:
        SafetyService().process(
            output_with(reply="I will deliver it tomorrow morning."),
            original_feedback="Please deliver it tomorrow.",
        )

    assert "unsupported_deadline" in exc_info.value.reasons


def test_fixed_assumptions_notices() -> None:
    assert get_assumptions_notice("zh-CN") == (
        "以下内容是基于原始反馈生成的沟通假设，不代表说话者的真实意图。"
    )
    assert get_assumptions_notice("en") == (
        "The following is a communication hypothesis based on the provided feedback, "
        "not a claim about the speaker's true intention."
    )


def test_reply_only_safety_softens_certainty() -> None:
    reply = SafetyService().process_reply(
        "They definitely want a shorter version.",
        original_feedback="Please improve this.",
    )

    assert reply == "They may want a shorter version."
