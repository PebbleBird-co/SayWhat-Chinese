from app.models.requests import RegenerateReplyRequest
from app.prompts.reply import build_reply_prompts


def test_reply_prompt_uses_fixed_analysis_without_requesting_full_analysis() -> None:
    request = RegenerateReplyRequest(
        feedback="Please improve this draft.",
        explicit_requests=["Revise the draft."],
        possible_directions=["The structure may need adjustment."],
        confirmation_gaps=["Which section should change?"],
        speaker_role="boss",
        task_context="writing",
        reply_tone="direct",
        reply_strategy="clarify_first",
        language="en",
    )

    system_prompt, user_prompt = build_reply_prompts(request)

    assert "do not rerun, replace, or expand the analysis" in system_prompt
    assert "Generate only the reply" in user_prompt
    assert "Do not return revised analysis fields" in user_prompt
    assert '"recommended_reply"' in user_prompt
    assert '"explicit_requests"' not in user_prompt.split("Required JSON schema:", 1)[1]
