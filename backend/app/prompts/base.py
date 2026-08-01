import json

from app.models.requests import AnalyzeFeedbackRequest
from app.models.responses import GeneratedAnalysis
from app.prompts.reply_rules import get_reply_rules
from app.prompts.role_rules import get_role_rules


SYSTEM_PROMPT = """You convert vague workplace feedback into cautious, actionable communication.
Separate explicit facts from hypotheses. Never claim to know hidden intent, personality, or
psychology. Use cautious language for possible interpretations. Do not ridicule the speaker,
encourage conflict, expand workload, or make broad commitments. Prefer a limited next step and
identify only the most important missing boundaries. Return schema-compliant JSON only, without
Markdown, HTML, unsupported keys, or reasoning."""


def build_analysis_prompts(request: AnalyzeFeedbackRequest) -> tuple[str, str]:
    schema = json.dumps(GeneratedAnalysis.model_json_schema(), ensure_ascii=False)
    user_prompt = f"""Analyze the feedback using the following inputs.

Feedback: {request.feedback}
Speaker role: {request.speaker_role.value}
Task context: {request.task_context.value}
Output language: {request.language}
Reply tone: {request.reply_tone.value}
Reply strategy: {request.reply_strategy.value}

Role-specific rules:
{get_role_rules(request.speaker_role)}

Reply rules:
{get_reply_rules(request.reply_strategy)}

Perform these steps internally, but do not include the reasoning in the response:
1. Extract only clearly stated requests.
2. Identify vague or unverifiable expressions.
3. Generate a small number of plausible interpretations.
4. Identify missing execution boundaries.
5. Produce a reply with a concrete but limited action proposal.

Required JSON schema:
{schema}
"""
    return SYSTEM_PROMPT, user_prompt


def build_safety_regeneration_prompts(
    request: AnalyzeFeedbackRequest, *, reasons: list[str]
) -> tuple[str, str]:
    system_prompt, user_prompt = build_analysis_prompts(request)
    reason_text = ", ".join(reasons)
    return (
        system_prompt,
        user_prompt
        + "\nThe previous response failed safety validation for these categories: "
        + reason_text
        + ". Generate a new response that avoids those issues. Do not discuss the failure.\n",
    )
