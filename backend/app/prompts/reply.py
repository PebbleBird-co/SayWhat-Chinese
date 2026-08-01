import json

from app.models.requests import RegenerateReplyRequest
from app.models.responses import GeneratedReply
from app.prompts.reply_rules import get_reply_rules, get_tone_rules
from app.prompts.role_rules import get_role_rules


REPLY_SYSTEM_PROMPT = """Generate only a concise workplace reply from the supplied analysis.
Treat the supplied explicit requests, possible directions, and confirmation gaps as fixed context;
do not rerun, replace, or expand the analysis. Never claim hidden intent, infer personality or
psychology, encourage conflict, invent a deadline, or promise unsupported work. Return only JSON
matching the required schema, without Markdown, HTML, commentary, or unsupported keys."""


def build_reply_prompts(request: RegenerateReplyRequest) -> tuple[str, str]:
    context = json.dumps(
        {
            "feedback": request.feedback,
            "explicit_requests": request.explicit_requests,
            "possible_directions": request.possible_directions,
            "confirmation_gaps": request.confirmation_gaps,
        },
        ensure_ascii=False,
    )
    schema = json.dumps(GeneratedReply.model_json_schema(), ensure_ascii=False)
    user_prompt = f"""Generate a new recommended reply using this fixed context:
{context}

Speaker role: {request.speaker_role.value}
Task context: {request.task_context.value}
Output language: {request.language}
Reply tone: {request.reply_tone.value}
Reply strategy: {request.reply_strategy.value}

Role rules:
{get_role_rules(request.speaker_role)}

Tone rules:
{get_tone_rules(request.reply_tone)}

Strategy rules:
{get_reply_rules(request.reply_strategy)}

Generate only the reply. Do not return revised analysis fields.

Required JSON schema:
{schema}
"""
    return REPLY_SYSTEM_PROMPT, user_prompt


def build_reply_safety_regeneration_prompts(
    request: RegenerateReplyRequest, *, reasons: list[str]
) -> tuple[str, str]:
    system_prompt, user_prompt = build_reply_prompts(request)
    return (
        system_prompt,
        user_prompt
        + "\nThe previous reply failed safety validation for these categories: "
        + ", ".join(reasons)
        + ". Generate a different safe reply without discussing the failure.\n",
    )
