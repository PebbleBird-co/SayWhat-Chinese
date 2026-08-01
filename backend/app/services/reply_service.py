import logging
import time

from app.core.exceptions import SafetyValidationFailedError
from app.llm.provider import LLMProvider
from app.models.requests import RegenerateReplyRequest
from app.models.responses import GeneratedReply, RegenerateReplyResponse, ResponseMeta
from app.prompts.reply import (
    build_reply_prompts,
    build_reply_safety_regeneration_prompts,
)
from app.services.safety_service import SafetyService


logger = logging.getLogger("app.safety")


class ReplyService:
    def __init__(
        self, provider: LLMProvider, safety_service: SafetyService | None = None
    ) -> None:
        self._provider = provider
        self._safety_service = safety_service or SafetyService()

    @property
    def model(self) -> str:
        return self._provider.model

    async def regenerate(
        self, request: RegenerateReplyRequest, *, request_id: str
    ) -> RegenerateReplyResponse:
        started_at = time.perf_counter()
        system_prompt, user_prompt = build_reply_prompts(request)
        generated = await self._provider.generate_structured(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_schema=GeneratedReply,
        )
        try:
            reply = self._safety_service.process_reply(
                generated.recommended_reply, original_feedback=request.feedback
            )
        except SafetyValidationFailedError as exc:
            logger.warning(
                "Reply safety validation requested regeneration",
                extra={"error_category": "SAFETY_VALIDATION_FAILED"},
            )
            repair_system_prompt, repair_user_prompt = (
                build_reply_safety_regeneration_prompts(request, reasons=exc.reasons)
            )
            generated = await self._provider.generate_structured(
                system_prompt=repair_system_prompt,
                user_prompt=repair_user_prompt,
                response_schema=GeneratedReply,
            )
            reply = self._safety_service.process_reply(
                generated.recommended_reply, original_feedback=request.feedback
            )

        processing_ms = round((time.perf_counter() - started_at) * 1000)
        return RegenerateReplyResponse(
            recommended_reply=reply,
            reply_strategy=request.reply_strategy,
            meta=ResponseMeta(
                request_id=request_id,
                model=self._provider.model,
                language=request.language,
                processing_ms=processing_ms,
            ),
        )
