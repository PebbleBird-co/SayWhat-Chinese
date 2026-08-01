from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes_analysis import router as analysis_router
from app.api.routes_health import router as health_router
from app.api.routes_reply import router as reply_router
from app.config import Settings, get_settings
from app.core.error_handlers import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import RequestContextMiddleware
from app.core.rate_limit import InMemoryRateLimiter
from app.llm.client import OpenAICompatibleProvider
from app.llm.provider import LLMProvider


def create_app(
    settings: Settings | None = None,
    llm_provider: LLMProvider | None = None,
    rate_limiter: InMemoryRateLimiter | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.app_log_level)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        settings.validate_runtime()
        yield

    application = FastAPI(title="Clarify Feedback Backend", lifespan=lifespan)
    if llm_provider is None and all(
        (settings.llm_api_key, settings.llm_base_url, settings.llm_model)
    ):
        llm_provider = OpenAICompatibleProvider(
            api_key=settings.llm_api_key or "",
            base_url=settings.llm_base_url or "",
            model=settings.llm_model or "",
            timeout_seconds=settings.llm_timeout_seconds,
            max_retries=settings.llm_max_retries,
        )
    application.state.llm_provider = llm_provider
    application.state.settings = settings
    application.state.rate_limiter = rate_limiter or InMemoryRateLimiter(
        requests=settings.rate_limit_requests,
        window_seconds=settings.rate_limit_window_seconds,
    )
    register_exception_handlers(application)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.add_middleware(RequestContextMiddleware)
    application.include_router(health_router, prefix="/api/v1")
    application.include_router(analysis_router, prefix="/api/v1")
    application.include_router(reply_router, prefix="/api/v1")
    return application


app = create_app()
