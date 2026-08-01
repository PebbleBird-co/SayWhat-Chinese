import logging
import time

from app.core.exceptions import SafetyValidationFailedError
from app.llm.provider import LLMProvider
from app.models.requests import AnalyzeFeedbackRequest
from app.models.responses import AnalyzeFeedbackResponse, GeneratedAnalysis, ResponseMeta
from app.prompts.base import build_analysis_prompts, build_safety_regeneration_prompts
from app.services.safety_service import SafetyService, get_assumptions_notice


logger = logging.getLogger("app.safety")


class AnalysisService:
    def __init__(
        self, provider: LLMProvider, safety_service: SafetyService | None = None
    ) -> None:
        self._provider = provider
        self._safety_service = safety_service or SafetyService()

    @property
    def model(self) -> str:
        return self._provider.model

    async def analyze(
        self, request: AnalyzeFeedbackRequest, *, request_id: str
    ) -> AnalyzeFeedbackResponse:
        started_at = time.perf_counter()
        system_prompt, user_prompt = build_analysis_prompts(request)
        generated = await self._provider.generate_structured(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_schema=GeneratedAnalysis,
        )
        try:
            generated = self._safety_service.process(
                generated, original_feedback=request.feedback
            )
        except SafetyValidationFailedError as exc:
            logger.warning(
                "Safety validation requested regeneration",
                extra={"error_category": "SAFETY_VALIDATION_FAILED"},
            )
            repair_system_prompt, repair_user_prompt = build_safety_regeneration_prompts(
                request, reasons=exc.reasons
            )
            generated = await self._provider.generate_structured(
                system_prompt=repair_system_prompt,
                user_prompt=repair_user_prompt,
                response_schema=GeneratedAnalysis,
            )
            generated = self._safety_service.process(
                generated, original_feedback=request.feedback
            )
        processing_ms = round((time.perf_counter() - started_at) * 1000)
        return AnalyzeFeedbackResponse(
            **generated.model_dump(),
            reply_strategy=request.reply_strategy,
            assumptions_notice=get_assumptions_notice(request.language),
            meta=ResponseMeta(
                request_id=request_id,
                model=self._provider.model,
                language=request.language,
                processing_ms=processing_ms,
            ),
        )
