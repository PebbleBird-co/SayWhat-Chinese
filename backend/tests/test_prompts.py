import pytest

from app.models.enums import SpeakerRole
from app.models.requests import AnalyzeFeedbackRequest
from app.prompts.base import build_analysis_prompts
from app.prompts.role_rules import get_role_rules


def make_request(role: SpeakerRole = SpeakerRole.boss) -> AnalyzeFeedbackRequest:
    return AnalyzeFeedbackRequest(
        feedback="Please improve this draft.",
        speaker_role=role,
        task_context="writing",
        reply_tone="professional",
        reply_strategy="clarify_first",
        language="en",
    )


@pytest.mark.parametrize("role", list(SpeakerRole))
def test_every_role_has_specific_rules(role: SpeakerRole) -> None:
    assert get_role_rules(role)


def test_analysis_prompt_contains_inputs_rules_schema_and_steps() -> None:
    system_prompt, user_prompt = build_analysis_prompts(make_request())

    assert "Never claim to know hidden intent" in system_prompt
    assert "Please improve this draft." in user_prompt
    assert "Speaker role: boss" in user_prompt
    assert "Reply strategy: clarify_first" in user_prompt
    assert "expected result" in user_prompt
    assert "ask at most two short questions" in user_prompt
    assert '"explicit_requests"' in user_prompt
    assert "do not include the reasoning" in user_prompt
