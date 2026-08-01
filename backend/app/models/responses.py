from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import ReplyStrategy


class StrictResponseModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PossibleDirection(StrictResponseModel):
    direction: str = Field(min_length=1)
    basis: str = Field(min_length=1)
    confidence: Literal["low", "medium", "high"]


class ResponseMeta(StrictResponseModel):
    request_id: str
    model: str
    language: Literal["zh-CN", "en"]
    processing_ms: int = Field(ge=0)


class AnalyzeFeedbackResponse(StrictResponseModel):
    explicit_requests: list[str] = Field(min_length=1)
    possible_directions: list[PossibleDirection] = Field(min_length=1)
    confirmation_gaps: list[str] = Field(min_length=1)
    recommended_reply: str = Field(min_length=1)
    reply_strategy: ReplyStrategy
    assumptions_notice: str = Field(min_length=1)
    meta: ResponseMeta


class GeneratedAnalysis(StrictResponseModel):
    explicit_requests: list[str] = Field(min_length=1)
    possible_directions: list[PossibleDirection] = Field(min_length=1)
    confirmation_gaps: list[str] = Field(min_length=1)
    recommended_reply: str = Field(min_length=1)


class RegenerateReplyResponse(StrictResponseModel):
    recommended_reply: str = Field(min_length=1)
    reply_strategy: ReplyStrategy
    meta: ResponseMeta


class GeneratedReply(StrictResponseModel):
    recommended_reply: str = Field(min_length=1)


class ErrorDetail(StrictResponseModel):
    code: str
    message: str
    request_id: str


class ErrorResponse(StrictResponseModel):
    error: ErrorDetail
