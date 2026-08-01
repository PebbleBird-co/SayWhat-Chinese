import unicodedata
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.config import get_settings
from app.models.enums import ReplyStrategy, ReplyTone, SpeakerRole, TaskContext


FeedbackText = Annotated[str, Field(description="The original workplace feedback")]


def _validate_feedback(value: str) -> str:
    value = value.strip()
    visible_characters = [character for character in value if not character.isspace()]

    if len(visible_characters) < 2:
        raise ValueError("Feedback must contain at least two visible characters.")
    if len(value) > get_settings().max_input_chars:
        raise ValueError(
            f"Feedback must not exceed {get_settings().max_input_chars} characters."
        )
    if not any(unicodedata.category(character)[0] in {"L", "N"} for character in value):
        raise ValueError("Feedback must contain letters or numbers.")
    return value


def _validate_context_items(value: list[str]) -> list[str]:
    cleaned = [item.strip() for item in value]
    if any(not item for item in cleaned):
        raise ValueError("Analysis context items must not be empty.")
    return cleaned


class AnalyzeFeedbackRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    feedback: FeedbackText
    speaker_role: SpeakerRole
    task_context: TaskContext
    reply_tone: ReplyTone = ReplyTone.professional
    reply_strategy: ReplyStrategy = ReplyStrategy.confirm_and_execute
    language: Literal["zh-CN", "en"] = "zh-CN"

    _feedback_validator = field_validator("feedback")(_validate_feedback)


class RegenerateReplyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    feedback: FeedbackText
    explicit_requests: list[str] = Field(min_length=1)
    possible_directions: list[str] = Field(min_length=1)
    confirmation_gaps: list[str] = Field(min_length=1)
    speaker_role: SpeakerRole
    task_context: TaskContext
    reply_tone: ReplyTone = ReplyTone.professional
    reply_strategy: ReplyStrategy = ReplyStrategy.confirm_and_execute
    language: Literal["zh-CN", "en"] = "zh-CN"

    _feedback_validator = field_validator("feedback")(_validate_feedback)
    _context_validator = field_validator(
        "explicit_requests", "possible_directions", "confirmation_gaps"
    )(_validate_context_items)
