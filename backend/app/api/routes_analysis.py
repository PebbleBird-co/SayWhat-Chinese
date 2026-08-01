import logging
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, Request

from app.core.rate_limit import enforce_rate_limit
from app.core.exceptions import (
    APIError,
    InvalidLLMResponseError,
    LLMTimeoutError,
    LLMUnavailableError,
    SafetyValidationFailedError,
)
from app.llm.provider import LLMProvider
from app.llm.client import OpenAICompatibleProvider
from app.models.requests import AnalyzeFeedbackRequest
from app.models.responses import AnalyzeFeedbackResponse, ErrorResponse
from app.services.analysis_service import AnalysisService


router = APIRouter(tags=["analysis"])
logger = logging.getLogger("app.analysis")


def get_llm_provider(request: Request) -> LLMProvider:
    api_key = request.headers.get("x-llm-api-key", "").strip()
    base_url = request.headers.get("x-llm-base-url", "").strip()
    model = request.headers.get("x-llm-model", "").strip()
    supplied = (api_key, base_url, model)

    if any(supplied):
        if not all(supplied):
            raise APIError(
                status_code=422,
                code="INVALID_INPUT",
                message="API key, LLM base URL, and model must be provided together.",
            )
        if len(api_key) > 4096 or len(base_url) > 2048 or len(model) > 200:
            raise APIError(
                status_code=422,
                code="INVALID_INPUT",
                message="The temporary LLM configuration is too long.",
            )
        parsed_url = urlparse(base_url)
        is_local_http = parsed_url.scheme == "http" and parsed_url.hostname in {
            "localhost",
            "127.0.0.1",
            "::1",
        }
        if not parsed_url.hostname or not (
            parsed_url.scheme == "https" or is_local_http
        ):
            raise APIError(
                status_code=422,
                code="INVALID_INPUT",
                message="LLM base URL must use HTTPS, except for local development.",
            )
        settings = request.app.state.settings
        return OpenAICompatibleProvider(
            api_key=api_key,
            base_url=base_url,
            model=model,
            timeout_seconds=settings.llm_timeout_seconds,
            max_retries=settings.llm_max_retries,
        )

    provider = request.app.state.llm_provider
    if provider is None:
        raise APIError(
            status_code=503,
            code="LLM_UNAVAILABLE",
            message="The LLM provider is not configured.",
        )
    return provider


def get_analysis_service(
    provider: LLMProvider = Depends(get_llm_provider),
) -> AnalysisService:
    return AnalysisService(provider)


@router.post(
    "/analyze",
    response_model=AnalyzeFeedbackResponse,
    dependencies=[Depends(enforce_rate_limit)],
    responses={
        422: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
        502: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
    },
)
async def analyze_feedback(
    payload: AnalyzeFeedbackRequest,
    request: Request,
    service: AnalysisService = Depends(get_analysis_service),
) -> AnalyzeFeedbackResponse:
    logger.info(
        "Analysis requested",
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
        return await service.analyze(payload, request_id=request.state.request_id)
    except SafetyValidationFailedError as exc:
        raise APIError(
            status_code=502,
            code="SAFETY_VALIDATION_FAILED",
            message="The generated response failed safety validation.",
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
