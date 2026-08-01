import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.exceptions import APIError


logger = logging.getLogger("app.errors")


def _request_id(request: Request) -> str:
    return getattr(request.state, "request_id", "unknown")


def _error_response(
    request: Request,
    *,
    status_code: int,
    code: str,
    message: str,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    request_id = _request_id(request)
    response_headers = {"X-Request-ID": request_id, **(headers or {})}
    return JSONResponse(
        status_code=status_code,
        headers=response_headers,
        content={
            "error": {
                "code": code,
                "message": message,
                "request_id": request_id,
            }
        },
    )


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(APIError)
    async def handle_api_error(request: Request, exc: APIError) -> JSONResponse:
        logger.warning(
            "Controlled API error",
            extra={
                "request_id": _request_id(request),
                "error_category": exc.code,
                "status_code": exc.status_code,
            },
        )
        return _error_response(
            request,
            status_code=exc.status_code,
            code=exc.code,
            message=exc.message,
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        first_error = exc.errors()[0] if exc.errors() else None
        message = (
            str(first_error.get("msg", "Invalid request input."))
            if first_error
            else "Invalid request input."
        )
        logger.warning(
            "Request validation failed",
            extra={
                "request_id": _request_id(request),
                "error_category": "INVALID_INPUT",
                "status_code": 422,
            },
        )
        return _error_response(
            request,
            status_code=422,
            code="INVALID_INPUT",
            message=message,
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        code = "INVALID_INPUT" if exc.status_code < 500 else "INTERNAL_ERROR"
        logger.warning(
            "HTTP error",
            extra={
                "request_id": _request_id(request),
                "error_category": code,
                "status_code": exc.status_code,
            },
        )
        return _error_response(
            request,
            status_code=exc.status_code,
            code=code,
            message=str(exc.detail),
            headers=exc.headers,
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, _exc: Exception) -> JSONResponse:
        logger.error(
            "Unexpected internal error",
            extra={
                "request_id": _request_id(request),
                "error_category": "INTERNAL_ERROR",
                "status_code": 500,
            },
        )
        return _error_response(
            request,
            status_code=500,
            code="INTERNAL_ERROR",
            message="An unexpected internal error occurred.",
        )
