import logging

from fastapi import APIRouter, Depends, Request

from app.api.routes_analysis import get_llm_provider
from app.core.exceptions import (
    APIError,
    InvalidLLMResponseError,
    LLMTimeoutError,
    LLMUnavailableError,
    SafetyValidationFailedError,
)
from app.core.rate_limit import enforce_rate_limit
from app.llm.provider import LLMProvider
from app.models.requests import RegenerateReplyRequest
from app.models.responses import ErrorResponse, RegenerateReplyResponse
from app.services.reply_service import ReplyService


router = APIRouter(tags=["reply"])
logger = logging.getLogger("app.reply")


def get_reply_service(
    provider: LLMProvider = Depends(get_llm_provider),
) -> ReplyService:
    return ReplyService(provider)


@router.post(
    "/reply",
    response_model=RegenerateReplyResponse,
    dependencies=[Depends(enforce_rate_limit)],
    responses={
        422: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
        502: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
    },
)
async def regenerate_reply(
    payload: RegenerateReplyRequest,
    request: Request,
    service: ReplyService = Depends(get_reply_service),
) -> RegenerateReplyResponse:
    logger.info(
        "Reply regeneration requested",
        extra={
            "request_id": request.state.request_id,
            "speaker_role": payload.speaker_role.value,
            "task_context": payload.task_context.value,
            "reply_tone": payload.reply_tone.value,
            "reply_strategy": payload.reply_strategy.value,
            "provider_model": service.model,
        },
    )
    try:
        return await service.regenerate(payload, request_id=request.state.request_id)
    except SafetyValidationFailedError as exc:
        raise APIError(
            status_code=502,
            code="SAFETY_VALIDATION_FAILED",
            message="The generated reply failed safety validation.",
        ) from exc
    except InvalidLLMResponseError as exc:
        raise APIError(
            status_code=502,
            code="INVALID_LLM_RESPONSE",
            message="The LLM provider returned an invalid structured response.",
        ) from exc
    except LLMTimeoutError as exc:
        raise APIError(
            status_code=503,
            code="LLM_TIMEOUT",
            message="The LLM provider timed out.",
        ) from exc
    except LLMUnavailableError as exc:
        raise APIError(
            status_code=503,
            code="LLM_UNAVAILABLE",
            message="The LLM provider is unavailable.",
        ) from exc
